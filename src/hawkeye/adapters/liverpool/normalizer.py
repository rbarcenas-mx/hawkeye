import re
from typing import Any

from bs4 import BeautifulSoup, Tag

from hawkeye.application.schemas import NormalizedProduct

BASE_URL = "https://www.liverpool.com.mx"


def _absolute_url(url: str) -> str:
    return url if url.startswith("http") else f"{BASE_URL}{url}"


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


def _card_brand(card: Tag) -> str | None:
    """The brand is the first text of a card, after the optional sponsor tag."""
    for text in card.stripped_strings:
        if text.lower() != "patrocinado":
            return text
    return None


def parse_listing_html(html: str, platform: str = "liverpool") -> list[NormalizedProduct]:
    """Parse a rendered Liverpool category page into NormalizedProducts.

    Selector: links with `data-testid="{id}-card-card-link"`. A card's current
    price is the text of its `font-bold` price span; the original price is the
    `line-through` span. Raises LiverpoolStructureError if no cards are found.
    """
    soup = BeautifulSoup(html, "html.parser")
    cards = soup.select("a[data-testid$='-card-card-link']")
    if not cards:
        raise LiverpoolStructureError(
            "Liverpool category page: no a[data-testid$='-card-card-link'] elements found"
        )

    products: list[NormalizedProduct] = []
    seen_ids: set[str] = set()
    for card in cards:
        external_id = str(card.get("data-testid", "")).split("-")[0]
        link = card.get("href")
        title_el = card.select_one("img[alt]")
        if not external_id or not link or title_el is None:
            continue
        if external_id in seen_ids:
            continue
        seen_ids.add(external_id)

        current_el = card.select_one("span.font-bold")
        old_el = card.select_one("span.line-through")
        current_price = _parse_price(current_el.get_text(strip=True) if current_el else None)
        original_price = _parse_price(old_el.get_text(strip=True) if old_el else None)
        if current_price is None:
            continue

        is_sponsored = "patrocinado" in card.get_text(" ", strip=True).lower()

        img = card.select_one("img")
        products.append(
            NormalizedProduct(
                external_id=external_id,
                platform=platform,
                title=str(title_el.get("alt") or title_el.get_text(strip=True)),
                url=_absolute_url(str(link)),
                thumbnail_url=str(img.get("src")) if img else None,
                current_price=current_price,
                official_reference_price=original_price,
                currency="MXN",
                is_sponsored=is_sponsored,
                brand=_card_brand(card),
            )
        )

    return products


def parse_pdp_html(html: str, platform: str = "liverpool") -> NormalizedProduct:
    """Parse a rendered Liverpool product page.

    Prices are read from the rendered DOM (`data-testid="discounted"` for the
    current price, `data-testid="original"` for the reference price) since the
    previous #__NEXT_DATA__ JSON block is no longer served. The SKU comes from
    the canonical URL. Raises LiverpoolStructureError if the price is missing.
    """
    soup = BeautifulSoup(html, "html.parser")

    current_el = soup.select_one("[data-testid='discounted']")
    original_el = soup.select_one("[data-testid='original'] .line-through")
    current_price = _parse_price(current_el.get_text(strip=True) if current_el else None)
    if current_price is None:
        raise LiverpoolStructureError(
            "Liverpool PDP: no [data-testid='discounted'] price element found"
        )
    original_price = _parse_price(original_el.get_text(strip=True) if original_el else None)

    link = soup.select_one("link[rel=canonical]")
    url = str(link.get("href")) if link else None
    match = re.search(r"/(\d{6,15})$", url or "")
    external_id = match.group(1) if match else ""

    h1 = soup.find("h1")
    title = h1.get_text(strip=True) if h1 else ""
    img = soup.select_one("img")

    return NormalizedProduct(
        external_id=external_id,
        platform=platform,
        title=title,
        url=str(url) if url else "",
        thumbnail_url=str(img.get("src")) if img else None,
        current_price=current_price,
        official_reference_price=original_price,
        currency="MXN",
        is_sponsored=False,
    )
