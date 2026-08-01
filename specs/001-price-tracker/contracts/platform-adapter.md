# Contract: PlatformAdapter

**Type**: Abstract interface (Python ABC) — the hexagonal port that all platform adapters implement.

**Location**: `src/hawkeye/application/ports.py`

## Purpose

Define the contract that every e-commerce platform adapter must fulfill. The domain layer depends on this contract, not on concrete API clients. Adding a new platform (Amazon, Liverpool, etc.) requires only a new adapter — no changes to domain, application, or API layers.

## Interface

```python
from abc import ABC, abstractmethod
from pydantic import BaseModel
from typing import List


class CategoryInfo(BaseModel):
    """Normalized category data from a platform."""
    external_id: str
    name: str


class NormalizedProduct(BaseModel):
    """Product data after normalization from raw platform response."""
    external_id: str
    platform: str
    title: str
    url: str
    thumbnail_url: str | None
    current_price: float
    official_reference_price: float | None
    currency: str


class PlatformAdapter(ABC):
    """Contract for e-commerce platform data access.

    Each platform (Mercado Libre, Amazon, etc.) provides an implementation
    that transforms raw API responses into domain-normalized structures.
    """

    @property
    @abstractmethod
    def platform_name(self) -> str:
        """Unique identifier for this platform (e.g., 'mercadolibre')."""
        ...

    @abstractmethod
    async def authenticate(self) -> None:
        """Obtain or refresh an access token for API calls.

        Called once before any data-fetching operations. Tokens are stored
        externally (Credential Manager / .env) and loaded by the adapter.
        """
        ...

    @abstractmethod
    async def get_categories(self) -> List[CategoryInfo]:
        """Fetch all available categories from the platform.

        Returns:
            List of CategoryInfo with external_id and name for each category.
            The user selects which ones to track from this list.
        """
        ...

    @abstractmethod
    async def get_items(self, category_id: str, limit: int = 100, offset: int = 0) -> List[NormalizedProduct]:
        """Fetch items from a specific category.

        Args:
            category_id: Platform's external category identifier.
            limit: Max items to return (platform may cap this).
            offset: Pagination offset for items beyond the first page.

        Returns:
            List of NormalizedProduct objects. Pydantic validation at the
            adapter boundary catches structural API changes before they
            reach the domain layer.
        """
        ...

    @abstractmethod
    async def get_item_detail(self, external_id: str) -> NormalizedProduct | None:
        """Fetch full details for a single product.

        Args:
            external_id: Platform's item identifier.

        Returns:
            NormalizedProduct or None if the item is not found.
        """
        ...
```

## Implementations

### MercadoLibreAdapter (MVP)

- `platform_name` → `"mercadolibre"`
- `authenticate()` → OAuth 2.0 client credentials / authorization code flow via `POST /oauth/token`
- `get_categories()` → `GET /sites/MLM/categories` → transform to `List[CategoryInfo]`
- `get_items(category_id)` → `GET /sites/MLM/search?category={category_id}&limit=50&offset=0` (paginate to reach 100)
- `get_item_detail(external_id)` → `GET /items/{external_id}`

### AmazonAdapter (Deferred)

- To be implemented when Amazon PA-API access is available
- Same contract, different API endpoints
- No domain layer changes required

## Contract Test (Constitution Requirement)

Every adapter must have at least one test validating `get_items()` parsing + normalization:

```python
# tests/contract/test_ml_normalizer.py

def test_normalizes_ml_search_result():
    """Given a real (or fixture) ML search response, verify NormalizedProduct fields."""
    raw_response = load_fixture("ml_search_single_item.json")
    adapter = MercadoLibreAdapter(...)
    products = await adapter.get_items("MLM1051", limit=1)

    assert len(products) == 1
    product = products[0]
    assert product.platform == "mercadolibre"
    assert product.external_id.startswith("MLM")
    assert product.title != ""
    assert product.url.startswith("https://")
    assert product.current_price > 0
    assert product.currency in ("MXN", "USD", "ARS")
```

## Rate Limiting & Retries (Adapter Responsibility)

Each adapter must:
- Respect platform rate limits (track per-minute request count)
- Implement exponential backoff on 429 / 503 responses
- Max 3 retries before marking the category as errored
- Log each request (URL, status) without credentials or tokens
