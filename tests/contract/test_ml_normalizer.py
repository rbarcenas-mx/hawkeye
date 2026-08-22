from pathlib import Path

import pytest

from hawkeye.adapters.mercadolibre.normalizer import normalize_item, normalize_search

FIXTURE = Path(__file__).parent / "fixtures" / "ml_search_response.json"


@pytest.fixture(scope="module")
def search_payload() -> dict:
    import json

    return json.loads(FIXTURE.read_text())


def test_normalize_search_returns_products(search_payload: dict) -> None:
    products = normalize_search(search_payload)

    assert len(products) == 3


def test_normalized_product_contract(search_payload: dict) -> None:
    products = normalize_search(search_payload)

    for product in products:
        assert product.external_id.startswith("MLM")
        assert product.title.strip() != ""
        assert product.url.startswith("https://articulo.mercadolibre.com.mx/")
        assert product.current_price > 0
        assert product.currency == "MXN"


def test_item_without_original_price_is_optional(search_payload: dict) -> None:
    item = search_payload["results"][1]

    product = normalize_item(item)

    assert product.official_reference_price is None
    assert product.current_price == 8500.0
