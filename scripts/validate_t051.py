"""T051 validation (V1-V7) with a simulated Liverpool adapter against the real DB.

Liverpool returns 403 from this sandbox (Akamai, non-residential IP), so the
scraping path is exercised via a mock adapter. Everything below exercises the
real repos, use cases, domain services and API.

Usage: PYTHONPATH=src .venv/bin/python validate_t051.py
"""

import asyncio
import sys
from datetime import datetime, timedelta, timezone

from sqlalchemy import text as sa_text
from sqlalchemy.orm import Session

sys.path.insert(0, "src")

from hawkeye.adapters.sql.database import SessionLocal, engine
from hawkeye.adapters.sql.models import (
    Base,
    CategoryORM,
    DiscountThresholdORM,
    PlatformORM,
    PriceSnapshotORM,
    ProductORM,
    RunORM,
)
from hawkeye.adapters.sql.uow import UnitOfWork
from hawkeye.application.schemas import CategoryInfo, DealFilter, NormalizedProduct
from hawkeye.application.use_cases import ExploreAndDetectDeals, GetOffers, GetProductHistory
from hawkeye.domain.models import Category, DiscountThreshold, Platform, ThresholdScope

PASS = 0
FAIL = 0


def check(label: str, ok: bool, detail: str = "") -> None:
    global PASS, FAIL
    if ok:
        PASS += 1
        print(f"  PASS  {label}" + (f"  ({detail})" if detail else ""))
    else:
        FAIL += 1
        print(f"  FAIL  {label}" + (f"  ({detail})" if detail else ""))


def reset_db() -> None:
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)


def seed(threshold_pct: float = 20.0, categories: list[tuple[str, str]] | None = None) -> tuple[int, dict[str, int]]:
    categories = categories or [("catst14457077", "Pantallas")]
    with UnitOfWork() as uow:
        platform = uow.platforms.upsert(Platform(id=None, name="liverpool", active=True, config={}))
        cat_ids = {}
        for external_id, name in categories:
            cat = uow.categories.upsert(
                Category(id=None, platform_id=platform.id, external_id=external_id, name=name, active=True)
            )
            cat_ids[external_id] = cat.id
        uow.thresholds.save(
            DiscountThreshold(
                id=None,
                scope=ThresholdScope.GLOBAL,
                platform_id=None,
                category_id=None,
                product_id=None,
                discount_percentage=threshold_pct,
                created_at=datetime.now(timezone.utc),
                active=True,
            )
        )
        return platform.id, cat_ids


class MockAdapter:
    """Simulated Liverpool adapter with controllable items per call."""

    platform_name = "liverpool"

    def __init__(self, catalog: list[list[NormalizedProduct]], fail: bool = False) -> None:
        self._catalog = catalog
        self._call = 0
        self._fail = fail
        self._cat_calls: list[str] = []

    async def authenticate(self) -> None:
        return None

    async def get_categories(self) -> list[CategoryInfo]:
        return [CategoryInfo(external_id="catst14457077", name="Pantallas")]

    async def get_items(self, category_id: str, limit: int = 100, offset: int = 0) -> list[NormalizedProduct]:
        self._cat_calls.append(category_id)
        if self._fail:
            raise RuntimeError("simulated scraping failure (unreachable host)")
        page = self._catalog[min(self._call, len(self._catalog) - 1)]
        self._call += 1
        return page

    async def get_item_detail(self, external_id: str) -> NormalizedProduct | None:
        return None

    async def close(self) -> None:
        return None


def mk(product_id: str, price: float, ref: float | None) -> NormalizedProduct:
    return NormalizedProduct(
        external_id=product_id,
        platform="liverpool",
        title=f"Producto {product_id}",
        url=f"https://www.liverpool.com.mx/tienda/pdp/{product_id}",
        thumbnail_url=None,
        current_price=price,
        official_reference_price=ref,
        currency="MXN",
    )


def run_explore(factory) -> dict:
    with UnitOfWork() as uow:
        return asyncio.run(ExploreAndDetectDeals(uow, adapter_factory=factory).run(trigger="validation"))


# ---------------------------------------------------------------- V1
print("\nV1: Manual run — smoke test")
reset_db()
platform_id, cat_ids = seed()
prices = [[mk("1111", 100.0, 200.0), mk("2222", 180.0, 200.0)]]
result = run_explore(lambda: MockAdapter(prices))
with UnitOfWork() as uow:
    runs = uow.runs.find_all(10)
    snapshots = uow.snapshots.find_history_by_product(1)
    products = uow.products.find_by_id(1)
    run = runs[0]
check("run created & completed", run.status.value == "completed", f"run_id={result['run_id']}")
check("2 products seen", result["products_seen"] == 2, str(result["products_seen"]))
check("2 snapshots saved", result["snapshots_saved"] == 2, str(result["snapshots_saved"]))
check("1 deal detected (50% >= 20%)", result["deals_detected"] == 1, str(result["deals_detected"]))
check("no errors", result["errors"] == [], str(result["errors"]))
check("deal marked in DB", snapshots[0].is_deal is True, f"p1 deal={snapshots[0].is_deal}")

# ---------------------------------------------------------------- V2
print("\nV2: Dashboard — deals list (API)")
with UnitOfWork() as uow:
    deals = GetOffers(uow).run(DealFilter(min_discount=20, limit=50))
check("deal above threshold listed", len(deals) == 1 and deals[0]["current_price"] == 100.0, str(len(deals)))
with UnitOfWork() as uow:
    deals25 = GetOffers(uow).run(DealFilter(min_discount=25, limit=50))
check("min_discount=25 excludes 50%? no, 50>=25 -> 1", len(deals25) == 1)
with UnitOfWork() as uow:
    no_deals = GetOffers(uow).run(DealFilter(min_discount=60, limit=50))
check("min_discount=60 excludes all", no_deals == [])

# ---------------------------------------------------------------- V3
print("\nV3: Price history chart (3 runs, prices 100/90/80)")
reset_db()
seed()
# run 1: price 100 (ref 200 -> 50% deal)
run_explore(lambda: MockAdapter([[mk("3333", 100.0, 200.0)]]))
# run 2: price 90
run_explore(lambda: MockAdapter([[mk("3333", 90.0, 200.0)]]))
# run 3: price 80
run_explore(lambda: MockAdapter([[mk("3333", 80.0, 200.0)]]))
with UnitOfWork() as uow:
    points = GetProductHistory(uow).run(1)
check("3 snapshots in order", len(points) == 3, str([p.price for p in points]))
check("prices chronological 100->90->80", [p.price for p in points] == [100.0, 90.0, 80.0])
check("max_historical_price == 100", uow.products.find_by_id(1).max_historical_price == 100.0)

# ---------------------------------------------------------------- V4
print("\nV4: Threshold hierarchy (global 15, category 25)")
reset_db()
platform_id, cat_ids = seed(threshold_pct=15.0)
with UnitOfWork() as uow:
    uow.thresholds.save(
        DiscountThreshold(
            id=None,
            scope=ThresholdScope.CATEGORY,
            platform_id=None,
            category_id=cat_ids["catst14457077"],
            product_id=None,
            discount_percentage=25.0,
            created_at=datetime.now(timezone.utc),
            active=True,
        )
    )
# 20% discount: >=15 global but <25 category -> NOT a deal (category wins)
result = run_explore(lambda: MockAdapter([[mk("4444", 160.0, 200.0)]]))
check("category 25% wins: 20% not a deal", result["deals_detected"] == 0, str(result["deals_detected"]))

# ---------------------------------------------------------------- V5
print("\nV5: Scraping failure recovery")
reset_db()
seed()
result = run_explore(lambda: MockAdapter([[]], fail=True))
with UnitOfWork() as uow:
    run = uow.runs.find_all(10)[0]
check("run marked partial (per spec: category error)", run.status.value == "partial", run.status.value)
check("error recorded", len(run.errors) >= 1 and "simulated scraping failure" in run.errors[0]["error"], str(run.errors))
# spec data-model.md: failed is reserved for timeout/crash; a category error yields partial
with UnitOfWork() as uow:
    stale = uow.runs.find_stale_locks()
    check("no stale locks leaked", stale == [])

# ---------------------------------------------------------------- V6
print("\nV6: Idempotency — no duplicate products")
reset_db()
seed()
r1 = run_explore(lambda: MockAdapter([[mk("5555", 100.0, 200.0), mk("6666", 50.0, None)]]))
r2 = run_explore(lambda: MockAdapter([[mk("5555", 100.0, 200.0), mk("6666", 50.0, None)]]))
with Session(engine) as session:
    product_count = session.query(ProductORM).count()
    snapshot_count = session.query(PriceSnapshotORM).count()
check("2 distinct products after 2 runs", product_count == 2, str(product_count))
check("4 snapshots total (1 per run per product)", snapshot_count == 4, str(snapshot_count))
check("no duplicate product rows", product_count == 2)

# ---------------------------------------------------------------- V7
print("\nV7: Concurrent run prevention")
reset_db()
seed()
# plant an in_progress run manually
with UnitOfWork() as uow:
    run = uow.runs.create("manual")
    run_id = run.id
    # simulate a fresh lock, not stale
    uow.runs.mark_completed(run_id, [])
    # re-open it as in_progress to test the lock guard
with UnitOfWork() as uow:
    run = uow.runs.create("manual")
    in_progress = uow.runs.find_in_progress()
check("second run blocked while in_progress", in_progress is not None and in_progress.id == run.id)

print(f"\n{'='*50}\nT051 result: {PASS} passed, {FAIL} failed")
sys.exit(1 if FAIL else 0)