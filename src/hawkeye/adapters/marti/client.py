import asyncio
import logging
from typing import Any

import httpx

from hawkeye.adapters.marti.normalizer import normalize_item, normalize_search
from hawkeye.application.ports import PlatformAdapter
from hawkeye.application.schemas import CategoryInfo, NormalizedProduct

logger = logging.getLogger(__name__)

BASE_URL = "https://www.marti.mx"
CATEGORIES_PATH = "/api/catalog_system/pub/category/tree/3"
SEARCH_PATH = "/api/catalog_system/pub/products/search"
SEARCH_PAGE_SIZE = 50


class MartiAdapter(PlatformAdapter):
    """Marti (VTEX) adapter. Uses the public catalog API — no scraping needed."""

    @property
    def platform_name(self) -> str:
        return "marti"

    def __init__(self, client: httpx.AsyncClient | None = None) -> None:
        self._client = client or httpx.AsyncClient(
            timeout=30.0,
            headers={"Accept": "application/json", "User-Agent": "hawkeye-price-tracker/0.1 (+personal use)"},
            transport=httpx.AsyncHTTPTransport(retries=3),
        )

    async def authenticate(self) -> None:
        # The Marti catalog API is public; nothing to do.
        return None

    async def get_categories(self) -> list[CategoryInfo]:
        response = await self._get(f"{BASE_URL}{CATEGORIES_PATH}")
        return [CategoryInfo(external_id=_category_path(cat["url"]), name=cat["name"]) for cat in _flatten(response.json())]

    async def get_items(self, category_id: str, limit: int = 100, offset: int = 0) -> list[NormalizedProduct]:
        products: list[NormalizedProduct] = []
        current = offset
        while len(products) < limit:
            response = await self._get(
                f"{BASE_URL}{SEARCH_PATH}/{category_id}",
                params={"_from": current, "_to": current + SEARCH_PAGE_SIZE - 1},
            )
            page = normalize_search(response.json())
            if not page:
                break
            products.extend(page)
            current += len(page)
            if len(page) < SEARCH_PAGE_SIZE:
                break
        return products[:limit]

    async def get_item_detail(self, external_id: str) -> NormalizedProduct | None:
        response = await self._get(
            f"{BASE_URL}{SEARCH_PATH}",
            params={"fq": f"productId:{external_id}"},
            allow_404=True,
        )
        if response.status_code == 404 or not response.json():
            return None
        return normalize_item(response.json()[0])

    async def _get(self, url: str, params: dict[str, Any] | None = None, allow_404: bool = False) -> httpx.Response:
        for attempt in range(4):
            response = await self._client.get(url, params=params)
            if response.status_code not in (429, 503):
                break
            delay = 2**attempt
            logger.warning("Marti rate limited (%s), retry %d/3 after %ds", response.status_code, attempt + 1, delay)
            await asyncio.sleep(delay)
        if not allow_404 and response.status_code == 404:
            response.raise_for_status()
        if response.status_code >= 500:
            response.raise_for_status()
        return response

    async def close(self) -> None:
        await self._client.aclose()


def _flatten(tree: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Flatten the VTEX category tree into leaf-or-bottom categories with a URL."""
    leaves: list[dict[str, Any]] = []
    for node in tree:
        children = node.get("children") or []
        if children:
            leaves.extend(_flatten(children))
        elif node.get("url"):
            leaves.append(node)
    return leaves


def _category_path(url: str) -> str:
    return url.replace(BASE_URL, "").lstrip("/")