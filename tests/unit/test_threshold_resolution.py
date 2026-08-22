from datetime import datetime, timezone

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from hawkeye.adapters.sql.models import Base
from hawkeye.adapters.sql.uow import UnitOfWork
from hawkeye.domain.models import DiscountThreshold, ThresholdScope


@pytest.fixture
def uow():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine)
    with UnitOfWork(session=Session()) as session:
        yield session


def _threshold(scope: ThresholdScope, platform_id=None, category_id=None, product_id=None, pct=20.0):
    return DiscountThreshold(
        id=None,
        scope=scope,
        platform_id=platform_id,
        category_id=category_id,
        product_id=product_id,
        discount_percentage=pct,
        created_at=datetime.now(timezone.utc),
        active=True,
    )


def test_global_threshold(uow) -> None:
    uow.thresholds.save(_threshold(ThresholdScope.GLOBAL, pct=20.0))

    assert uow.thresholds.find_applicable(platform_id=1, category_id=1, product_id=1).discount_percentage == 20.0


def test_category_overrides_global(uow) -> None:
    uow.thresholds.save(_threshold(ThresholdScope.GLOBAL, pct=20.0))
    uow.thresholds.save(_threshold(ThresholdScope.CATEGORY, category_id=1, pct=30.0))

    assert uow.thresholds.find_applicable(platform_id=1, category_id=1, product_id=1).discount_percentage == 30.0


def test_product_overrides_category(uow) -> None:
    uow.thresholds.save(_threshold(ThresholdScope.GLOBAL, pct=20.0))
    uow.thresholds.save(_threshold(ThresholdScope.CATEGORY, category_id=1, pct=30.0))
    uow.thresholds.save(_threshold(ThresholdScope.PRODUCT, product_id=1, pct=40.0))

    assert uow.thresholds.find_applicable(platform_id=1, category_id=1, product_id=1).discount_percentage == 40.0


def test_platform_overrides_global(uow) -> None:
    uow.thresholds.save(_threshold(ThresholdScope.GLOBAL, pct=20.0))
    uow.thresholds.save(_threshold(ThresholdScope.PLATFORM, platform_id=1, pct=35.0))

    assert uow.thresholds.find_applicable(platform_id=1, category_id=1, product_id=1).discount_percentage == 35.0


def test_no_override_falls_to_global(uow) -> None:
    uow.thresholds.save(_threshold(ThresholdScope.GLOBAL, pct=20.0))

    assert uow.thresholds.find_applicable(platform_id=1, category_id=None, product_id=None).discount_percentage == 20.0
