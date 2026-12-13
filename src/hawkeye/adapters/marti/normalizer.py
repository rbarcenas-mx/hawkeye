from typing import Any

from pydantic import ValidationError

from hawkeye.application.schemas import NormalizedProduct

_PRODUCT_URL = "https://www.marti.mx/{link_text}/p"


def normalize_item(raw: dict[str, Any], platform: str = "marti") -> NormalizedProduct:
    """Transform a VTEX product from the Marti catalog API into a NormalizedProduct.

    Picks the cheapest available seller across all SKUs. Raises ValidationError
    when required fields are missing or no seller is available.
    """
    try:
        link_text = raw["linkText"]
        offers = [
            seller["commertialOffer"]
            for item in raw["items"]
            for seller in item["sellers"]
            if seller["commertialOffer"]["AvailableQuantity"] > 0
        ]
        if not offers:
            raise KeyError("items[].sellers[].commertialOffer.AvailableQuantity")
        best = min(offers, key=lambda offer: offer["Price"])

        images = raw.get("items", [{}])[0].get("images", [])
        return NormalizedProduct(
            external_id=str(raw["productId"]),
            platform=platform,
            title=raw["productName"],
            url=_PRODUCT_URL.format(link_text=link_text),
            thumbnail_url=images[0]["imageUrl"] if images else None,
            current_price=best["Price"],
            official_reference_price=best.get("ListPrice"),
            currency="MXN",
        )
    except KeyError as exc:
        raise ValidationError.from_exception_data(
            "NormalizedProduct", [{"type": "missing", "loc": (exc.args[0],), "input": raw}]
        ) from exc


def normalize_search(payload: list[dict[str, Any]], platform: str = "marti") -> list[NormalizedProduct]:
    """Transform a full /products/search response (JSON array) into NormalizedProducts.

    Items without any available seller (out of stock) are skipped, not raised.
    """
    products: list[NormalizedProduct] = []
    for item in payload:
        try:
            products.append(normalize_item(item, platform))
        except ValidationError:
            continue
    return products