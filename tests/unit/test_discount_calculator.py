from datetime import datetime, timezone
from typing import Any

import pytest

from hawkeye.domain.models import DiscountThreshold, ThresholdScope
from hawkeye.domain.services import compute_discount, is_deal
from tests import factories


class TestComputeDiscount:
    def test_uses_official_reference_when_present(self):
        product = factories.product(max_historical_price=200.0)
        ref, ref_type, pct = compute_discount(product, 150.0, 200.0)

        assert ref == 200.0
        assert ref_type.value == "official"
        assert pct == 25.0

    def test_falls_back_to_historical_max(self):
        product = factories.product(max_historical_price=200.0)
        ref, ref_type, pct = compute_discount(product, 150.0, None)

        assert ref == 200.0
        assert ref_type.value == "historical_max"
        assert pct == 25.0

    def test_returns_none_when_no_reference(self):
        product = factories.product(max_historical_price=0.0)
        ref, ref_type, pct = compute_discount(product, 150.0, None)

        assert pct is None

    def test_zero_discount_when_price_equals_reference(self):
        product = factories.product(max_historical_price=150.0)
        ref, ref_type, pct = compute_discount(product, 150.0, None)

        assert pct == 0.0


class TestIsDeal:
    def test_deal_when_discount_meets_threshold(self):
        assert is_deal(25.0, 20.0) is True

    def test_not_deal_when_discount_below_threshold(self):
        assert is_deal(15.0, 20.0) is False

    def test_not_deal_when_no_discount(self):
        assert is_deal(None, 20.0) is False
