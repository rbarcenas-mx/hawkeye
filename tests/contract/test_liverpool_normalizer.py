from pathlib import Path

import pytest

from hawkeye.adapters.liverpool.normalizer import (
    LiverpoolStructureError,
    parse_listing_html,
    parse_pdp_html,
)

CATEGORY_FIXTURE = Path(__file__).parent / "fixtures" / "liverpool_category_page.html"
PDP_FIXTURE = Path(__file__).parent / "fixtures" / "liverpool_pdp_page.html"


def test_normalizes_liverpool_listing_html() -> None:
    html = CATEGORY_FIXTURE.read_text()
    products = parse_listing_html(html)

    assert len(products) >= 1
    product = products[0]
    assert product.platform == "liverpool"
    assert product.external_id.isdigit()  # Liverpool SKU
    assert product.title != ""
    assert product.url.startswith("https://www.liverpool.com.mx/tienda/pdp/")
    assert product.current_price > 0
    assert product.currency == "MXN"
    assert any(p.is_sponsored for p in products)  # "Patrocinado" cards are flagged


def test_sponsored_card_is_flagged() -> None:
    products = parse_listing_html(CATEGORY_FIXTURE.read_text())

    sponsored = [p for p in products if p.is_sponsored]
    assert len(sponsored) == 1
    assert sponsored[0].external_id == "1196171912"


def test_product_without_list_price_is_optional() -> None:
    products = parse_listing_html(CATEGORY_FIXTURE.read_text())

    no_ref = [p for p in products if p.official_reference_price is None]
    assert len(no_ref) == 3
    assert no_ref[0].external_id == "1196171912"
    assert no_ref[0].current_price == 29999.0


def test_normalizes_liverpool_pdp_json() -> None:
    product = parse_pdp_html(PDP_FIXTURE.read_text())

    assert product.external_id == "1194987966"
    assert product.title == "Laptop thin & light ai 14-hc0250la 14 pulgadas full hd intel core ultra 5 225 integradas 8 gb ram 512 gb ssd"
    assert product.current_price == 10999.2
    assert product.official_reference_price == 19829.0
    assert product.currency == "MXN"


def test_fails_loudly_on_missing_cards() -> None:
    with pytest.raises(LiverpoolStructureError):
        parse_listing_html("<html><body><p>no cards here</p></body></html>")


def test_fails_loudly_on_missing_price_info() -> None:
    with pytest.raises(LiverpoolStructureError):
        parse_pdp_html("<html><body><h1>Title only</h1></body></html>")


def test_extracts_brand_from_card() -> None:
    card = (
        '<a data-testid="123-card-card-link" href="/tienda/pdp/x/123">'
        "<span>Patrocinado</span><img alt='Beige'><p>CALVIN KLEIN JEANS</p>"
        '<span class="font-bold">$500</span></a>'
    )
    assert parse_listing_html(card)[0].brand == "CALVIN KLEIN JEANS"
