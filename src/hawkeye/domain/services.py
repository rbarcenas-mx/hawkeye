import unicodedata
from dataclasses import dataclass
from urllib.parse import unquote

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


SEARCH_PREFIX = "search:"


def _plain(text: str) -> str:
    """Lowercase and strip accents so "Suéter" matches "sueter"."""
    decomposed = unicodedata.normalize("NFKD", text.lower())
    return "".join(c for c in decomposed if not unicodedata.combining(c))


@dataclass(frozen=True)
class SearchProfile:
    """What the user is hunting for: target brands, garments and the candidate cut-off."""

    brands: list[str]
    garments: list[str]
    candidate_threshold: float

    def queries(self) -> list[str]:
        return [f"{garment} {brand}" for brand in self.brands for garment in self.garments]

    def matches_brand(self, brand: str | None) -> bool:
        return brand is not None and _plain(brand).startswith(tuple(_plain(b) for b in self.brands))

    def matches_garment(self, url: str) -> bool:
        """Men's target garment, judged by the URL slug: card titles are sometimes just a color."""
        parts = unquote(url).split("/pdp/")[-1].split("/")[0]
        words = _plain(parts).split("-")
        kinds = {_plain(g).split()[0] for g in self.garments}
        return words[0] in kinds and "hombre" in words and "pijama" not in words
