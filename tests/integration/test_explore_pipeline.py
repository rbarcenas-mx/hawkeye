import asyncio
from datetime import datetime, timezone

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from hawkeye.adapters.sql.models import Base
from hawkeye.adapters.sql.uow import UnitOfWork
from hawkeye.application.schemas import CategoryInfo, NormalizedProduct
from hawkeye.application.use_cases import ExploreAndDetectDeals
from hawkeye.domain.models import Category, DiscountThreshold, Platform, ThresholdScope


class FakeLiverpoolAdapter:
    @property
    def platform_name(self) -> str:
        return "liverpool"

    def __init__(self) -> None:
        self._called: list[str] = []

    async def authenticate(self) -> None:
        self._called.append("authenticate")

    async def get_categories(self) -> list[CategoryInfo]:
        self._called.append("get_categories")
        return [CategoryInfo(external_id="catst14457077", name="Pantallas")]

    async def get_items(self, category_id: str, limit: int = 100, offset: int = 0) -> list[NormalizedProduct]:
        self._called.append(f"get_items:{category_id}")
        return [
            NormalizedProduct(
                external_id="1199018171",
                platform="liverpool",
                title="Television Samsung 55 4K UHD Smart TV",
                url="https://www.liverpool.com.mx/tienda/pdp/television-samsung-55/1199018171",
                thumbnail_url=None,
                current_price=100.0,
                official_reference_price=200.0,
                currency="MXN",
            ),
            NormalizedProduct(
                external_id="1199023456",
                platform="liverpool",
                title="Pantalla LG 50 4K UHD Smart TV",
                url="https://www.liverpool.com.mx/tienda/pdp/pantalla-lg-50/1199023456",
                thumbnail_url=None,
                current_price=100.0,
                official_reference_price=None,
                currency="MXN",
            ),
        ]

    async def get_item_detail(self, external_id: str) -> NormalizedProduct | None:
        return None

    async def close(self) -> None:
        pass


@pytest.fixture
def session():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine)
    return Session()


@pytest.fixture
def seeded(session):
    with UnitOfWork(session=session) as uow:
        platform = uow.platforms.upsert(
            Platform(id=None, name="liverpool", active=True, config={})
        )
        uow.categories.upsert(
            Category(id=None, platform_id=platform.id, external_id="catst14457077", name="Pantallas", active=True)
        )
        uow.thresholds.save(
            DiscountThreshold(
                id=None,
                scope=ThresholdScope.GLOBAL,
                platform_id=None,
                category_id=None,
                product_id=None,
                discount_percentage=20.0,
                created_at=datetime.now(timezone.utc),
                active=True,
            )
        )
        return platform.id


def test_full_explore_pipeline(session, seeded) -> None:
    uow = UnitOfWork(session=session)
    result = asyncio.run(
        ExploreAndDetectDeals(uow, adapter_registry={"liverpool": FakeLiverpoolAdapter}).run(trigger="test")
    )

    with UnitOfWork(session=session) as check:
        run = check.runs.find_all(1)[0]
        assert run.status.value == "completed"

        snapshots = check.snapshots.find_history_by_product(1)
        assert len(snapshots) == 1
        assert snapshots[0].is_deal is True
        assert snapshots[0].discount_percentage == 50.0

        product = check.products.find_by_id(1)
        assert product.current_price == 100.0
        assert product.max_historical_price == 100.0

        snapshots2 = check.snapshots.find_history_by_product(2)
        assert len(snapshots2) == 1
        assert snapshots2[0].is_deal is False
        assert snapshots2[0].discount_percentage == 0.0

        assert result["run_id"] > 0
        assert result["products_seen"] == 2
        assert result["snapshots_saved"] == 2
        assert result["deals_detected"] == 1
        assert result["errors"] == []
