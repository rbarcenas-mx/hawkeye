import logging
from datetime import datetime, timezone
from typing import Any

from hawkeye.adapters.liverpool.client import LiverpoolAdapter
from hawkeye.adapters.marti.client import MartiAdapter
from hawkeye.adapters.sql.uow import UnitOfWork
from hawkeye.application.schemas import DealFilter
from hawkeye.domain.models import (
    Category,
    DiscountThreshold,
    Platform,
    PriceSnapshot,
    Product,
    Run,
    ThresholdScope,
)
from hawkeye.domain.services import SEARCH_PREFIX, DiscountCalculator, OfferDetector, SearchProfile

logger = logging.getLogger(__name__)

ADAPTER_REGISTRY: dict[str, type] = {
    "liverpool": LiverpoolAdapter,
    "marti": MartiAdapter,
}


class ConfigurePlatform:
    """Register a platform and persist the user-selected active categories.

    Liverpool and Marti need no credentials; category selection is the only configuration.
    """

    def __init__(
        self,
        uow: UnitOfWork,
        adapter_registry: dict[str, type] = ADAPTER_REGISTRY,
    ) -> None:
        self._uow = uow
        self._adapter_registry = adapter_registry

    async def configure(self, platform: str, category_ids: list[str]) -> dict[str, Any]:
        adapter = self._adapter_registry[platform]()
        try:
            available = await adapter.get_categories()
        finally:
            await adapter.close()

        selected_ids = set(category_ids)
        with self._uow:
            platform = self._uow.platforms.upsert(
                Platform(id=None, name=adapter.platform_name, active=True, config={})
            )
            assert platform.id is not None
            active_categories = []
            for cat in available:
                is_active = cat.external_id in selected_ids
                self._uow.categories.upsert(
                    Category(
                        id=None,
                        platform_id=platform.id,
                        external_id=cat.external_id,
                        name=cat.name,
                        active=is_active,
                    )
                )
                if is_active:
                    active_categories.append(cat.external_id)
            platform_id = platform.id

        return {"platform_id": platform_id, "active_categories": active_categories}


class ExploreAndDetectDeals:
    """Run the full exploration pipeline for all configured platforms/categories."""

    def __init__(
        self,
        uow: UnitOfWork,
        adapter_registry: dict[str, type] = ADAPTER_REGISTRY,
        max_items_per_category: int = 200,
        search_profile: SearchProfile | None = None,
    ) -> None:
        self._uow = uow
        self._adapter_registry = adapter_registry
        self._max_items_per_category = max_items_per_category
        self._search_profile = search_profile

    async def run(self, trigger: str = "manual") -> dict[str, Any]:
        with self._uow:
            stale = self._uow.runs.find_stale_locks()
            for run in stale:
                assert run.id is not None
                self._uow.runs.mark_failed(run.id, [{"error": "stale lock recovered"}])

            in_progress = self._uow.runs.find_in_progress()
            if in_progress:
                logger.warning("Run %s already in progress; skipping", in_progress.id)
                return {
                    "run_id": in_progress.id,
                    "products_seen": 0,
                    "snapshots_saved": 0,
                    "deals_detected": 0,
                    "errors": [],
                }

            run = self._uow.runs.create(trigger)
            run_id = run.id
            assert run_id is not None

            active_thresholds = self._uow.thresholds.find_all_active()

            errors: list[dict[str, Any]] = []
            total_snapshots = 0
            total_deals = 0
            started = datetime.now(timezone.utc)

            for platform in self._uow.platforms.find_active():
                adapter = self._adapter_registry[platform.name]()
                try:
                    await adapter.authenticate()
                    assert platform.id is not None
                    if platform.name == "liverpool" and self._search_profile is not None:
                        self._sync_search_categories(platform.id, self._search_profile)
                    categories = self._uow.categories.find_active_by_platform(platform.id)
                    # Searches go first so a product found both ways gets the candidate rules.
                    categories.sort(key=lambda c: not c.external_id.startswith(SEARCH_PREFIX))
                    seen: set[str] = set()
                    for category in categories:
                        profile = (
                            self._search_profile
                            if category.external_id.startswith(SEARCH_PREFIX)
                            else None
                        )
                        try:
                            products = await adapter.get_items(
                                category.external_id, limit=self._max_items_per_category
                            )
                        except Exception as exc:  # noqa: BLE001 - per-category isolation
                            logger.error("Category %s failed: %s", category.external_id, exc)
                            errors.append({"category": category.external_id, "error": str(exc)})
                            continue

                        logger.info("Category %s: %d items", category.external_id, len(products))
                        for normalized in products:
                            assert category.id is not None
                            if normalized.external_id in seen:
                                continue
                            # A search also returns other brands; keep only the target ones.
                            if profile is not None and not profile.matches_brand(normalized.brand):
                                continue
                            seen.add(normalized.external_id)
                            product = self._to_product(platform.id, normalized)
                            saved = self._uow.products.upsert_by_external_id(product)
                            if self._process_product(saved, category.id, run_id, active_thresholds, profile):
                                total_deals += 1
                            total_snapshots += 1
                except Exception as exc:  # noqa: BLE001 - per-platform isolation
                    logger.error("Platform %s failed: %s", platform.name, exc)
                    errors.append({"platform": platform.name, "error": str(exc)})
                finally:
                    await adapter.close()

            self._uow.runs.mark_completed(run_id, errors)
            logger.info(
                "Run %s finished in %.1fs: %d snapshots, %d deals, %d errors",
                run_id,
                (datetime.now(timezone.utc) - started).total_seconds(),
                total_snapshots,
                total_deals,
                len(errors),
            )
            return {
                "run_id": run_id,
                "products_seen": total_snapshots,
                "snapshots_saved": total_snapshots,
                "deals_detected": total_deals,
                "errors": errors,
            }

    def _sync_search_categories(self, platform_id: int, profile: SearchProfile) -> None:
        """Make the stored search categories mirror the configured queries."""
        wanted = {f"{SEARCH_PREFIX}{query}": query for query in profile.queries()}
        for category in self._uow.categories.find_active_by_platform(platform_id):
            if category.external_id.startswith(SEARCH_PREFIX) and category.external_id not in wanted:
                category.active = False
                self._uow.categories.upsert(category)
        for external_id, query in wanted.items():
            self._uow.categories.upsert(
                Category(
                    id=None,
                    platform_id=platform_id,
                    external_id=external_id,
                    name=f"Search: {query}",
                    active=True,
                )
            )

    @staticmethod
    def _to_product(platform_id: int, normalized: Any) -> Product:
        now = datetime.now(timezone.utc)
        return Product(
            id=None,
            platform_id=platform_id,
            external_id=normalized.external_id,
            name=normalized.title,
            brand=normalized.brand,
            url=normalized.url,
            thumbnail_url=normalized.thumbnail_url,
            current_price=normalized.current_price,
            max_historical_price=normalized.current_price,
            first_seen=now,
            last_seen=now,
            active=True,
            metadata={"official_reference_price": normalized.official_reference_price},
        )

    @staticmethod
    def _resolve_threshold(
        thresholds: list[DiscountThreshold],
        platform_id: int,
        category_id: int | None,
        product_id: int | None,
    ) -> DiscountThreshold:
        # Hierarchy: product -> category -> platform -> global (most specific wins).
        for threshold in thresholds:
            if threshold.active is False:
                continue
            if threshold.scope == ThresholdScope.PRODUCT and threshold.product_id == product_id:
                return threshold
        for threshold in thresholds:
            if threshold.scope == ThresholdScope.CATEGORY and threshold.category_id == category_id:
                return threshold
        for threshold in thresholds:
            if threshold.scope == ThresholdScope.PLATFORM and threshold.platform_id == platform_id:
                return threshold
        for threshold in thresholds:
            if threshold.scope == ThresholdScope.GLOBAL:
                return threshold
        return DiscountThreshold(
            id=None,
            scope=ThresholdScope.GLOBAL,
            platform_id=None,
            category_id=None,
            product_id=None,
            discount_percentage=30.0,
            created_at=datetime.now(timezone.utc),
            active=True,
        )

    def _process_product(
        self,
        product: Product,
        category_id: int,
        run_id: int,
        active_thresholds: list[DiscountThreshold],
        profile: SearchProfile | None = None,
    ) -> bool:
        """Upsert snapshot, compute discount, mark deal, bump max historical price."""
        assert product.id is not None

        official_ref = product.metadata.get("official_reference_price")
        ref_final, ref_type, discount_pct = DiscountCalculator.compute(product, product.current_price, official_ref)
        threshold = self._resolve_threshold(active_thresholds, product.platform_id, category_id, product.id)
        if profile is None:
            deal = OfferDetector.is_deal(discount_pct, threshold.discount_percentage)
        else:
            # Candidate only (not yet verified against other stores).
            deal = profile.matches_garment(product.url) and OfferDetector.is_deal(
                discount_pct, profile.candidate_threshold
            )

        snapshot = PriceSnapshot(
            id=None,
            product_id=product.id,
            category_id=category_id,
            run_id=run_id,
            timestamp=datetime.now(timezone.utc),
            price=product.current_price,
            official_reference_price=official_ref,
            reference_type=ref_type,
            reference_price_final=ref_final,
            discount_percentage=discount_pct,
            is_deal=deal,
            raw_json=None,
        )
        self._uow.snapshots.insert(snapshot)

        if product.current_price > product.max_historical_price:
            self._uow.products.update_max_historical(product.id, product.current_price)
        return deal


class GetOffers:
    def __init__(self, uow: UnitOfWork) -> None:
        self._uow = uow

    def run(self, filter: DealFilter) -> list[dict[str, Any]]:
        with self._uow:
            return self._uow.snapshots.find_deals(filter)


class GetProductHistory:
    def __init__(self, uow: UnitOfWork) -> None:
        self._uow = uow

    def run(self, product_id: int) -> list[Any]:
        with self._uow:
            return self._uow.snapshots.find_history_by_product(product_id)


class GetProductDetail:
    def __init__(self, uow: UnitOfWork) -> None:
        self._uow = uow

    def run(self, product_id: int) -> Product | None:
        with self._uow:
            return self._uow.products.find_by_id(product_id)


class GetRunHistory:
    def __init__(self, uow: UnitOfWork) -> None:
        self._uow = uow

    def run(self, limit: int = 50) -> list[Run]:
        with self._uow:
            return self._uow.runs.find_all(limit)
