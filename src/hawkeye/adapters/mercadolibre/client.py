import asyncio
import logging
from datetime import datetime, timedelta, timezone
from typing import Any

import httpx

from hawkeye.adapters.mercadolibre.normalizer import normalize_item, normalize_search
from hawkeye.adapters.secrets import get_secret
from hawkeye.application.ports import PlatformAdapter
from hawkeye.application.schemas import CategoryInfo, NormalizedProduct
from hawkeye.config import get_settings

logger = logging.getLogger(__name__)

API_BASE = "https://api.mercadolibre.com"
TOKEN_PATH = "/oauth/token"
SEARCH_PATH = "/sites/{site_id}/search"
CATEGORIES_PATH = "/sites/{site_id}/categories"
ITEM_PATH = "/items/{item_id}"


class MercadoLibreAdapter(PlatformAdapter):
    @property
    def platform_name(self) -> str:
        return "mercadolibre"

    def __init__(self, settings: Any | None = None, client: httpx.AsyncClient | None = None) -> None:
        self._settings = settings or get_settings()
        self._access_token: str | None = None
        self._token_expires_at: datetime | None = None
        self._client = client or httpx.AsyncClient(
            timeout=30.0,
            headers={"Accept": "application/json"},
            transport=httpx.AsyncHTTPTransport(retries=3),
        )

    @property
    def _credentials(self) -> tuple[str | None, str | None]:
        client_id = get_secret("ML_CLIENT_ID") or self._settings.ml_client_id
        client_secret = get_secret("ML_CLIENT_SECRET") or self._settings.ml_client_secret
        return client_id, client_secret

    async def authenticate(self) -> None:
        if self._access_token and self._token_expires_at and self._token_expires_at > datetime.now(timezone.utc):
            return

        client_id, client_secret = self._credentials
        if not client_id or not client_secret:
            raise RuntimeError("Mercado Libre credentials are not configured (ML_CLIENT_ID / ML_CLIENT_SECRET).")

        response = await self._client.post(
            f"{API_BASE}{TOKEN_PATH}",
            data={
                "grant_type": "client_credentials",
                "client_id": client_id,
                "client_secret": client_secret,
            },
        )
        response.raise_for_status()
        payload = response.json()

        self._access_token = payload["access_token"]
        expires_in = payload.get("expires_in", 21600)
        self._token_expires_at = datetime.now(timezone.utc) + timedelta(seconds=expires_in)
        logger.info("ML access token acquired (expires in %ss)", expires_in)

    async def get_categories(self) -> list[CategoryInfo]:
        await self.authenticate()
        response = await self._get(f"{API_BASE}{CATEGORIES_PATH.format(site_id=self._settings.ml_site_id)}")
        return [CategoryInfo(external_id=cat["id"], name=cat["name"]) for cat in response.json()]

    async def get_items(self, category_id: str, limit: int = 100, offset: int = 0) -> list[NormalizedProduct]:
        await self.authenticate()
        page_size = min(limit, 50)
        products: list[NormalizedProduct] = []

        # ML caps search results at 50 per page; paginate through until limit.
        current_offset = offset
        while len(products) < limit:
            remaining = limit - len(products)
            response = await self._get(
                f"{API_BASE}{SEARCH_PATH.format(site_id=self._settings.ml_site_id)}",
                params={"category": category_id, "limit": min(page_size, remaining), "offset": current_offset},
            )
            page = normalize_search(response.json())
            if not page:
                break
            products.extend(page)
            current_offset += len(page)

        return products

    async def get_item_detail(self, external_id: str) -> NormalizedProduct | None:
        await self.authenticate()
        response = await self._get(f"{API_BASE}{ITEM_PATH.format(item_id=external_id)}", allow_404=True)
        if response.status_code == 404:
            return None
        return normalize_item(response.json())

    async def _get(self, url: str, params: dict[str, Any] | None = None, allow_404: bool = False) -> httpx.Response:
        headers = {"Authorization": f"Bearer {self._access_token}"}
        for attempt in range(4):
            response = await self._client.get(url, params=params, headers=headers)
            if response.status_code not in (429, 503):
                break
            delay = 2**attempt
            logger.warning("ML rate limited (%s), retry %d/3 after %ds", response.status_code, attempt + 1, delay)
            await asyncio.sleep(delay)
        if not allow_404 and response.status_code == 404:
            response.raise_for_status()
        if response.status_code >= 500:
            response.raise_for_status()
        return response

    async def close(self) -> None:
        await self._client.aclose()
