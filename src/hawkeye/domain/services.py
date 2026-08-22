from hawkeye.domain.models import DiscountThreshold, Product, ReferenceType


def compute_discount(
    product: Product,
    current_price: float,
    official_reference_price: float | None,
) -> tuple[float, ReferenceType, float | None]:
    """Return (reference_price_final, reference_type, discount_percentage).

    Rules:
    1. Use official reference price if available.
    2. Else use product.max_historical_price if > 0.
    3. Else no discount can be computed.
    """
    if official_reference_price is not None and official_reference_price > 0:
        reference_final = official_reference_price
        ref_type = ReferenceType.OFFICIAL
    elif product.max_historical_price > 0:
        reference_final = product.max_historical_price
        ref_type = ReferenceType.HISTORICAL_MAX
    else:
        return 0.0, ReferenceType.OFFICIAL, None

    if reference_final <= 0:
        return reference_final, ref_type, None

    discount_pct = (reference_final - current_price) / reference_final * 100
    return reference_final, ref_type, discount_pct


def is_deal(discount_percentage: float | None, threshold: float) -> bool:
    if discount_percentage is None:
        return False
    return discount_percentage >= threshold


class DiscountCalculator:
    """Domain service: compute discount percentage and reference type."""

    @staticmethod
    def compute(
        product: Product,
        current_price: float,
        official_reference_price: float | None,
    ) -> tuple[float, ReferenceType, float | None]:
        return compute_discount(product, current_price, official_reference_price)


class ThresholdResolver:
    """Domain service: return the discount percentage of the applicable threshold."""

    @staticmethod
    def resolve(threshold: DiscountThreshold) -> float:
        return threshold.discount_percentage


class OfferDetector:
    """Domain service: decide whether a discount qualifies as a deal."""

    @staticmethod
    def is_deal(discount_percentage: float | None, threshold: float) -> bool:
        return is_deal(discount_percentage, threshold)
