from datetime import datetime, timedelta, timezone
from typing import Any

import json
from sqlalchemy.orm import Session

from hawkeye.application.repositories import (
    CategoryRepository,
    PlatformRepository,
    ProductRepository,
    RunRepository,
    SnapshotRepository,
    ThresholdRepository,
)
from hawkeye.application.schemas import DealFilter, PriceHistoryPoint
from hawkeye.domain.models import (
    Category,
    DiscountThreshold,
    Platform,
    PriceSnapshot,
    Product,
    ReferenceType,
    Run,
    RunStatus,
    ThresholdScope,
)
from hawkeye.adapters.sql.models import (
    CategoryORM,
    DiscountThresholdORM,
    PlatformORM,
    PriceSnapshotORM,
    ProductORM,
    RunORM,
)


class SQLProductRepository(ProductRepository):
    def __init__(self, session: Session) -> None:
        self._session = session

    def upsert_by_external_id(self, product: Product) -> Product:
        orm = (
            self._session.query(ProductORM)
            .filter_by(platform_id=product.platform_id, external_id=product.external_id)
            .first()
        )
        if orm is None:
            orm = ProductORM(
                platform_id=product.platform_id,
                external_id=product.external_id,
                name=product.name,
                brand=product.brand,
                url=product.url,
                thumbnail_url=product.thumbnail_url,
                current_price=product.current_price,
                max_historical_price=product.max_historical_price,
                target_resale_price=product.target_resale_price,
                first_seen=product.first_seen,
                last_seen=product.last_seen,
                active=product.active,
                metadata_json=json.dumps(product.metadata) if product.metadata else None,
            )
            self._session.add(orm)
        else:
            orm.name = product.name
            orm.brand = product.brand or orm.brand
            orm.url = product.url
            orm.thumbnail_url = product.thumbnail_url
            orm.current_price = product.current_price
            orm.last_seen = product.last_seen
            orm.active = product.active
            orm.metadata_json = json.dumps(product.metadata) if product.metadata else None
        self._session.flush()
        return self._to_domain(orm)

    def find_by_id(self, product_id: int) -> Product | None:
        orm = self._session.query(ProductORM).filter_by(id=product_id).first()
        return self._to_domain(orm) if orm else None

    def update_max_historical(self, product_id: int, new_max: float) -> None:
        self._session.query(ProductORM).filter_by(id=product_id).filter(
            ProductORM.max_historical_price < new_max
        ).update({"max_historical_price": new_max})

    @staticmethod
    def _to_domain(orm: ProductORM) -> Product:
        return Product(
            id=orm.id,
            platform_id=orm.platform_id,
            external_id=orm.external_id,
            name=orm.name,
            brand=orm.brand,
            url=orm.url,
            thumbnail_url=orm.thumbnail_url,
            current_price=orm.current_price,
            max_historical_price=orm.max_historical_price,
            target_resale_price=orm.target_resale_price,
            first_seen=orm.first_seen,
            last_seen=orm.last_seen,
            active=orm.active,
            metadata=json.loads(orm.metadata_json) if orm.metadata_json else None,
        )


class SQLSnapshotRepository(SnapshotRepository):
    def __init__(self, session: Session) -> None:
        self._session = session

    def insert(self, snapshot: PriceSnapshot) -> PriceSnapshot:
        orm = PriceSnapshotORM(
            product_id=snapshot.product_id,
            category_id=snapshot.category_id,
            run_id=snapshot.run_id,
            timestamp=snapshot.timestamp,
            price=snapshot.price,
            official_reference_price=snapshot.official_reference_price,
            reference_type=snapshot.reference_type.value,
            reference_price_final=snapshot.reference_price_final,
            discount_percentage=snapshot.discount_percentage,
            is_deal=snapshot.is_deal,
            raw_json=snapshot.raw_json,
        )
        self._session.add(orm)
        self._session.flush()
        return PriceSnapshot(
            id=orm.id,
            product_id=orm.product_id,
            category_id=orm.category_id,
            run_id=orm.run_id,
            timestamp=orm.timestamp,
            price=orm.price,
            official_reference_price=orm.official_reference_price,
            reference_type=ReferenceType(orm.reference_type),
            reference_price_final=orm.reference_price_final,
            discount_percentage=orm.discount_percentage,
            is_deal=orm.is_deal,
            raw_json=orm.raw_json,
        )

    def find_history_by_product(self, product_id: int) -> list[PriceHistoryPoint]:
        rows = (
            self._session.query(PriceSnapshotORM)
            .filter_by(product_id=product_id)
            .order_by(PriceSnapshotORM.timestamp.asc())
            .all()
        )
        return [
            PriceHistoryPoint(
                date=row.timestamp,
                price=row.price,
                is_deal=row.is_deal,
                reference_type=row.reference_type,
                discount_percentage=row.discount_percentage,
            )
            for row in rows
        ]

    def find_deals(self, filter: DealFilter) -> list[dict[str, Any]]:
        query = self._session.query(
            PriceSnapshotORM, ProductORM, CategoryORM, PlatformORM
        ).join(
            ProductORM, PriceSnapshotORM.product_id == ProductORM.id
        ).join(
            CategoryORM, PriceSnapshotORM.category_id == CategoryORM.id
        ).join(
            PlatformORM, ProductORM.platform_id == PlatformORM.id
        ).filter(PriceSnapshotORM.is_deal == True)

        if filter.platform_id is not None:
            query = query.filter(ProductORM.platform_id == filter.platform_id)
        if filter.category_id is not None:
            query = query.filter(PriceSnapshotORM.category_id == filter.category_id)
        if filter.date_from is not None:
            query = query.filter(PriceSnapshotORM.timestamp >= filter.date_from)
        if filter.date_to is not None:
            query = query.filter(PriceSnapshotORM.timestamp <= filter.date_to)
        if filter.min_discount is not None:
            query = query.filter(PriceSnapshotORM.discount_percentage >= filter.min_discount)
        if filter.q:
            query = query.filter(ProductORM.name.ilike(f"%{filter.q}%"))

        total = query.count()
        rows = (
            query.order_by(PriceSnapshotORM.timestamp.desc())
            .offset(filter.offset)
            .limit(filter.limit)
            .all()
        )
        return [
            {
                "snapshot_id": row.PriceSnapshotORM.id,
                "timestamp": row.PriceSnapshotORM.timestamp,
                "product_id": row.ProductORM.id,
                "product_name": row.ProductORM.name,
                "product_url": row.ProductORM.url,
                "thumbnail_url": row.ProductORM.thumbnail_url,
                "platform_name": row.PlatformORM.name,
                "category_name": row.CategoryORM.name,
                "current_price": row.PriceSnapshotORM.price,
                "reference_price_final": row.PriceSnapshotORM.reference_price_final,
                "discount_percentage": row.PriceSnapshotORM.discount_percentage,
                "reference_type": row.PriceSnapshotORM.reference_type,
                "total": total,
            }
            for row in rows
        ]


class SQLRunRepository(RunRepository):
    def __init__(self, session: Session) -> None:
        self._session = session

    def create(self, trigger: str) -> Run:
        orm = RunORM(
            started_at=datetime.now(timezone.utc),
            status=RunStatus.IN_PROGRESS.value,
            errors_json="[]",
            trigger=trigger,
        )
        self._session.add(orm)
        self._session.flush()
        return self._to_domain(orm)

    def find_in_progress(self) -> Run | None:
        cutoff = datetime.now(timezone.utc) - timedelta(hours=2)
        orm = (
            self._session.query(RunORM)
            .filter(RunORM.status == RunStatus.IN_PROGRESS.value)
            .filter(RunORM.started_at >= cutoff)
            .first()
        )
        return self._to_domain(orm) if orm else None

    def find_stale_locks(self, max_age_seconds: int = 7200) -> list[Run]:
        cutoff = datetime.now(timezone.utc) - timedelta(seconds=max_age_seconds)
        rows = (
            self._session.query(RunORM)
            .filter(RunORM.status == RunStatus.IN_PROGRESS.value)
            .filter(RunORM.started_at < cutoff)
            .all()
        )
        return [self._to_domain(row) for row in rows]

    def mark_failed(self, run_id: int, errors: list[dict[str, Any]]) -> None:
        self._session.query(RunORM).filter_by(id=run_id).update(
            {
                "status": RunStatus.FAILED.value,
                "finished_at": datetime.now(timezone.utc),
                "errors_json": json.dumps(errors),
            }
        )

    def mark_completed(self, run_id: int, errors: list[dict[str, Any]]) -> None:
        status = RunStatus.PARTIAL.value if errors else RunStatus.COMPLETED.value
        self._session.query(RunORM).filter_by(id=run_id).update(
            {
                "status": status,
                "finished_at": datetime.now(timezone.utc),
                "errors_json": json.dumps(errors),
            }
        )

    def find_all(self, limit: int = 50) -> list[Run]:
        rows = (
            self._session.query(RunORM)
            .order_by(RunORM.started_at.desc())
            .limit(limit)
            .all()
        )
        return [self._to_domain(row) for row in rows]

    @staticmethod
    def _to_domain(orm: RunORM) -> Run:
        return Run(
            id=orm.id,
            started_at=orm.started_at,
            finished_at=orm.finished_at,
            status=RunStatus(orm.status),
            errors=json.loads(orm.errors_json) if orm.errors_json else [],
            trigger=orm.trigger,
        )


class SQLCategoryRepository(CategoryRepository):
    def __init__(self, session: Session) -> None:
        self._session = session

    def find_active_by_platform(self, platform_id: int) -> list[Category]:
        rows = (
            self._session.query(CategoryORM)
            .filter_by(platform_id=platform_id, active=True)
            .all()
        )
        return [self._to_domain(row) for row in rows]

    def find_by_id(self, category_id: int) -> Category | None:
        orm = self._session.query(CategoryORM).filter_by(id=category_id).first()
        return self._to_domain(orm) if orm else None

    def upsert(self, category: Category) -> Category:
        orm = (
            self._session.query(CategoryORM)
            .filter_by(platform_id=category.platform_id, external_id=category.external_id)
            .first()
        )
        if orm is None:
            orm = CategoryORM(
                platform_id=category.platform_id,
                external_id=category.external_id,
                name=category.name,
                active=category.active,
            )
            self._session.add(orm)
        else:
            orm.name = category.name
            orm.active = category.active
        self._session.flush()
        return self._to_domain(orm)

    @staticmethod
    def _to_domain(orm: CategoryORM) -> Category:
        return Category(
            id=orm.id,
            platform_id=orm.platform_id,
            external_id=orm.external_id,
            name=orm.name,
            active=orm.active,
        )


class SQLPlatformRepository(PlatformRepository):
    def __init__(self, session: Session) -> None:
        self._session = session

    def find_active(self) -> list[Platform]:
        rows = self._session.query(PlatformORM).filter_by(active=True).all()
        return [self._to_domain(row) for row in rows]

    def upsert(self, platform: Platform) -> Platform:
        orm = self._session.query(PlatformORM).filter_by(name=platform.name).first()
        if orm is None:
            orm = PlatformORM(
                name=platform.name,
                active=platform.active,
                config_json=json.dumps(platform.config) if platform.config else None,
            )
            self._session.add(orm)
        else:
            orm.active = platform.active
            orm.config_json = json.dumps(platform.config) if platform.config else None
        self._session.flush()
        return self._to_domain(orm)

    @staticmethod
    def _to_domain(orm: PlatformORM) -> Platform:
        return Platform(
            id=orm.id,
            name=orm.name,
            active=orm.active,
            config=json.loads(orm.config_json) if orm.config_json else None,
        )


class SQLThresholdRepository(ThresholdRepository):
    def __init__(self, session: Session) -> None:
        self._session = session

    def find_applicable(
        self,
        platform_id: int,
        category_id: int | None,
        product_id: int | None,
    ) -> DiscountThreshold:
        # Hierarchy: product -> category -> platform -> global
        candidates = [
            (ThresholdScope.PRODUCT, product_id),
            (ThresholdScope.CATEGORY, category_id),
            (ThresholdScope.PLATFORM, platform_id),
            (ThresholdScope.GLOBAL, None),
        ]
        for scope, target_id in candidates:
            query = self._session.query(DiscountThresholdORM).filter_by(
                scope=scope.value, active=True
            )
            if scope == ThresholdScope.PRODUCT:
                query = query.filter_by(product_id=target_id)
            elif scope == ThresholdScope.CATEGORY:
                query = query.filter_by(category_id=target_id)
            elif scope == ThresholdScope.PLATFORM:
                query = query.filter_by(platform_id=target_id)
            orm = query.order_by(DiscountThresholdORM.created_at.desc()).first()
            if orm:
                return self._to_domain(orm)
        # Should never happen if global is seeded; return a safe default
        return DiscountThreshold(
            id=None,
            scope=ThresholdScope.GLOBAL,
            platform_id=None,
            category_id=None,
            product_id=None,
            discount_percentage=20.0,
            created_at=datetime.now(timezone.utc),
            active=True,
        )

    def save(self, threshold: DiscountThreshold) -> DiscountThreshold:
        orm = DiscountThresholdORM(
            scope=threshold.scope.value,
            platform_id=threshold.platform_id,
            category_id=threshold.category_id,
            product_id=threshold.product_id,
            discount_percentage=threshold.discount_percentage,
            created_at=threshold.created_at,
            active=threshold.active,
        )
        self._session.add(orm)
        self._session.flush()
        return self._to_domain(orm)

    def find_all(self) -> list[DiscountThreshold]:
        rows = self._session.query(DiscountThresholdORM).all()
        return [self._to_domain(row) for row in rows]

    def find_all_active(self) -> list[DiscountThreshold]:
        rows = (
            self._session.query(DiscountThresholdORM)
            .filter_by(active=True)
            .order_by(DiscountThresholdORM.created_at.desc())
            .all()
        )
        return [self._to_domain(row) for row in rows]

    @staticmethod
    def _to_domain(orm: DiscountThresholdORM) -> DiscountThreshold:
        return DiscountThreshold(
            id=orm.id,
            scope=ThresholdScope(orm.scope),
            platform_id=orm.platform_id,
            category_id=orm.category_id,
            product_id=orm.product_id,
            discount_percentage=orm.discount_percentage,
            created_at=orm.created_at,
            active=orm.active,
        )
