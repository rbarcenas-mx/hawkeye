import json
import re
from typing import Any

from bs4 import BeautifulSoup

from hawkeye.application.schemas import NormalizedProduct


class LiverpoolStructureError(ValueError):
    """Raised when the expected Liverpool page structure is not found.

    A changed page structure must surface loudly, never return empty data.
    """


def _parse_price(value: str | None) -> float | None:
    if not value:
        return None
    cleaned = re.sub(r"[^0-9.]", "", value)
    if not cleaned:
        return None
    try:
        return float(cleaned)
    except ValueError:
        return None


def parse_listing_html(html: str, platform: str = "liverpool") -> list[NormalizedProduct]:
    """Parse a rendered Liverpool category page into NormalizedProducts.

    Raises LiverpoolStructureError if no product cards are found (structure change).
    """
    soup = BeautifulSoup(html, "html.parser")
    cards = soup.select("div.m-product-card[data-product-id]")
    if not cards:
        raise LiverpoolStructureError(
            "Liverpool category page: no .m-product-card[data-product-id] elements found"
        )

    products: list[NormalizedProduct] = []
    for card in cards:
        external_id = card.get("data-product-id")
        link = card.select_one("a[href*='/tienda/pdp/']")
        title_el = card.select_one(".m-product-card__title")
        if not external_id or not link or not title_el:
            continue

        current_el = card.select_one(".m-product-card__price--current")
        old_el = card.select_one(".m-product-card__price--old")
        current_price = _parse_price(current_el.get_text(strip=True) if current_el else None)
        original_price = _parse_price(old_el.get_text(strip=True) if old_el else None)
        if current_price is None:
            continue

        is_sponsored = bool(card.select_one(".m-product-card__badge")) or "patrocinado" in card.get_text(
            " ", strip=True
        ).lower()

        img = card.select_one("img")
        products.append(
            NormalizedProduct(
                external_id=str(external_id),
                platform=platform,
                title=title_el.get_text(strip=True),
                url=str(link["href"]),
                thumbnail_url=str(img.get("src")) if img else None,
                current_price=current_price,
                official_reference_price=original_price,
                currency="MXN",
                is_sponsored=is_sponsored,
            )
        )

    return products


def parse_pdp_html(html: str, platform: str = "liverpool") -> NormalizedProduct:
    """Parse a rendered Liverpool product page using the embedded priceInfo JSON.

    Raises LiverpoolStructureError if the priceInfo JSON is missing (structure change).
    """
    soup = BeautifulSoup(html, "html.parser")
    next_data = soup.find(id="__NEXT_DATA__")
    if next_data is None:
        raise LiverpoolStructureError("Liverpool PDP: no #__NEXT_DATA__ JSON block found")

    try:
        payload: dict[str, Any] = json.loads(next_data.get_text())
        data = payload["props"]["pageProps"]["productData"]
    except (json.JSONDecodeError, KeyError, TypeError) as exc:
        raise LiverpoolStructureError(f"Liverpool PDP: priceInfo JSON malformed: {exc}") from exc

    price_info = data.get("priceInfo", {})
    current_price = _parse_price(str(price_info.get("promoPrice") or price_info.get("price") or ""))
    if current_price is None:
        raise LiverpoolStructureError(f"Liverpool PDP: no valid price in priceInfo: {price_info}")

    external_id = str(data.get("sku") or data.get("productId") or "").strip()
    if not external_id:
        raise LiverpoolStructureError("Liverpool PDP: missing sku/productId")

    link = soup.select_one("link[rel=canonical]")
    url = link.get("href") if link else None
    h1 = soup.find("h1")
    title = data.get("title") or (h1.get_text(strip=True) if h1 else "") or ""
    img = soup.select_one("img")

    return NormalizedProduct(
        external_id=external_id,
        platform=platform,
        title=title,
        url=str(url) if url else f"https://www.liverpool.com.mx/tienda/pdp/{external_id}",
        thumbnail_url=str(img.get("src")) if img else None,
        current_price=current_price,
        official_reference_price=_parse_price(str(price_info.get("originalPrice") or "")),
        currency="MXN",
        is_sponsored=False,
    )
