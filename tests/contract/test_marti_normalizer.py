from hawkeye.adapters.marti.normalizer import normalize_item, normalize_search


def _raw_product(item_id="537598", price=499.0, list_price=699.0, available=3) -> dict:
    return {
        "productId": "1127994825",
        "productName": "Tank Under Armour Entrenamiento Hombre 6011120-452",
        "linkText": "tank-under-armour-entrenamiento-1127994825",
        "items": [
            {
                "itemId": item_id,
                "images": [{"imageUrl": "https://martimx.vteximg.com.br/arquivos/ids/1/a.webp"}],
                "sellers": [
                    {
                        "sellerName": "marti",
                        "commertialOffer": {"Price": price, "ListPrice": list_price, "AvailableQuantity": available},
                    }
                ],
            }
        ],
    }


def test_normalize_item_contract() -> None:
    product = normalize_item(_raw_product())

    assert product.external_id == "1127994825"
    assert product.platform == "marti"
    assert product.title.startswith("Tank Under Armour")
    assert product.url == "https://www.marti.mx/tank-under-armour-entrenamiento-1127994825/p"
    assert product.thumbnail_url.startswith("https://")
    assert product.current_price == 499.0
    assert product.official_reference_price == 699.0
    assert product.currency == "MXN"


def test_normalize_item_skips_out_of_stock() -> None:
    raw = [_raw_product(available=0)]

    assert normalize_search(raw) == []


def test_normalize_item_picks_cheapest_available_seller() -> None:
    raw = _raw_product()
    raw["items"].append(
        {
            "itemId": "999",
            "images": [],
            "sellers": [
                {"sellerName": "marti", "commertialOffer": {"Price": 450.0, "ListPrice": 650.0, "AvailableQuantity": 1}}
            ],
        }
    )

    product = normalize_item(raw)

    assert product.current_price == 450.0