from datetime import datetime, timezone
from typing import Any

from hawkeye.domain.models import Product


def product(
    id: int | None = None,
    platform_id: int = 1,
    external_id: str = "MLM123",
    name: str = "Test Product",
    url: str = "https://example.com/item",
    thumbnail_url: str | None = None,
    current_price: float = 100.0,
    max_historical_price: float = 150.0,
    active: bool = True,
    metadata: dict[str, Any] | None = None,
) -> Product:
    return Product(
        id=id,
        platform_id=platform_id,
        external_id=external_id,
        name=name,
        url=url,
        thumbnail_url=thumbnail_url,
        current_price=current_price,
        max_historical_price=max_historical_price,
        first_seen=datetime.now(timezone.utc),
        last_seen=datetime.now(timezone.utc),
        active=active,
        metadata=metadata,
    )
