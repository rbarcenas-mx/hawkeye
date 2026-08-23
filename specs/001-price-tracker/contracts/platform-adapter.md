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
    """Product data after normalization from raw platform data."""
    external_id: str
    platform: str
    title: str
    url: str
    thumbnail_url: str | None
    current_price: float
    official_reference_price: float | None
    currency: str
    is_sponsored: bool = False  # "Patrocinado" placements are excluded from tracked top-N


class PlatformAdapter(ABC):
    """Contract for e-commerce platform data access.

    Each platform (Liverpool, Amazon via Keepa, etc.) provides an implementation
    that transforms raw data (HTML pages and/or API responses) into
    domain-normalized structures.
    """

    @property
    @abstractmethod
    def platform_name(self) -> str:
        """Unique identifier for this platform (e.g., 'liverpool')."""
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
            adapter boundary catches structural changes (page markup or API)
            before they reach the domain layer. The adapter MUST fail loudly
            (typed error) when the page structure changes or the anti-bot
            challenge is not resolved — never return an empty list silently.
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

### LiverpoolAdapter (MVP)

- `platform_name` → `"liverpool"`
- No `authenticate()` needed — Liverpool pages render without authentication (no OAuth, no tokens)
- `get_categories()` → scrape the category listing (home / `categorias` page and `/tienda/{category}/catst{id}` pages) with Playwright → transform to `List[CategoryInfo]`
- `get_items(category_id)` → scrape the category page (`https://www.liverpool.com.mx/tienda/{category}/catst{id}`) with Playwright (renders prices that are absent from unrendered HTML); paginate to reach 100 organic items; exclude or flag "Patrocinado" (sponsored) cards
- `get_item_detail(external_id)` → scrape the product page (`https://www.liverpool.com.mx/tienda/pdp/{slug}/{id}`) with Playwright and parse the embedded `priceInfo` JSON (`originalPrice`, `promoPrice`, `price`, `discountLabel`) → `NormalizedProduct`

**Category coverage ceiling (verified 2026-08-22):** Liverpool exposes exactly 21 categories through its home navigation; there is no public sitemap or category-index page (both `/tienda/categorias` and `/sitemap.xml` return 404). Of those 21, four are promo/brand landings without a product grid (`apple`, `hot-sale`, `buen-fin`, `sostenibilidad`), leaving **17 scannable categories** as the real ceiling for this platform. Some category pages default to a brand landing and need `?showPLP` to render the grid. To scan more than 17 category streams, add another platform/source.

### AmazonAdapter (Deferred)

- To be implemented when Keepa API access is confirmed (licensed price-history dataset)
- Same contract, different data source (Keepa API)
- No domain layer changes required

## Contract Test (Constitution Requirement)

Every adapter must have at least one test validating `get_items()` parsing + normalization:

```python
# tests/contract/test_liverpool_normalizer.py

def test_normalizes_liverpool_listing_html():
    """Given a real (or fixture) Liverpool category-page HTML, verify NormalizedProduct fields."""
    html = load_fixture("liverpool_category_page.html")
    products = parse_listing_html(html)

    assert len(products) >= 1
    product = products[0]
    assert product.platform == "liverpool"
    assert product.external_id.isdigit()          # Liverpool SKU
    assert product.title != ""
    assert product.url.startswith("https://www.liverpool.com.mx/tienda/pdp/")
    assert product.current_price > 0
    assert product.currency == "MXN"
    assert any(p.is_sponsored for p in products)  # "Patrocinado" cards are flagged
```

## Rate Limiting, Politeness & Retries (Adapter Responsibility)

Each adapter must:
- Respect robots.txt and use a conservative request rate with jitter (no bursts across categories)
- Identify itself with an honest user-agent (no browser impersonation)
- Implement exponential backoff on transient failures (429 / 5xx / network errors)
- Max 3 retries before marking the category as errored
- Log each request (URL, status) without credentials or tokens
- Fail loudly (typed error) if the expected page markup is missing — a changed structure must surface, not return empty data
