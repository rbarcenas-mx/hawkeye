from typing import Any

from pydantic import ValidationError

from hawkeye.application.schemas import NormalizedProduct


def normalize_item(raw: dict[str, Any], platform: str = "mercadolibre") -> NormalizedProduct:
    """Transform a raw ML search/item dict into a NormalizedProduct.

    Raises ValidationError if required fields are missing or invalid.
    """
    try:
        return NormalizedProduct(
            external_id=raw["id"],
            platform=platform,
            title=raw["title"],
            url=raw["permalink"],
            thumbnail_url=raw.get("thumbnail"),
            current_price=raw["price"],
            official_reference_price=raw.get("original_price"),
            currency=raw["currency_id"],
        )
    except KeyError as exc:
        raise ValidationError.from_exception_data(
            "NormalizedProduct", [{"type": "missing", "loc": (exc.args[0],), "input": raw}]
        ) from exc


def normalize_search(payload: dict[str, Any], platform: str = "mercadolibre") -> list[NormalizedProduct]:
    """Transform a full /sites/MLM/search response into NormalizedProducts."""
    return [normalize_item(item, platform) for item in payload.get("results", [])]
