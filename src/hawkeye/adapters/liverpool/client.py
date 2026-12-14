import asyncio
import logging
import random
import re
from typing import Any
from urllib.parse import quote_plus

from playwright.async_api import async_playwright

from hawkeye.adapters.liverpool.normalizer import (
    LiverpoolStructureError,
    parse_listing_html,
    parse_pdp_html,
)
from hawkeye.application.ports import PlatformAdapter
from hawkeye.application.schemas import CategoryInfo, NormalizedProduct
from hawkeye.domain.services import SEARCH_PREFIX

logger = logging.getLogger(__name__)

BASE_URL = "https://www.liverpool.com.mx"
HOME_URL = f"{BASE_URL}/tienda/home"
UA = "hawkeye-price-tracker/0.1 (+personal use)"
MAX_RETRIES = 3


class LiverpoolAdapter(PlatformAdapter):
    @property
    def platform_name(self) -> str:
        return "liverpool"

    def __init__(self, headless: bool = False) -> None:
        # ponytail: Akamai blocks Playwright's headless Chromium (403 Access Denied);
        # headed mode renders fine. Run under a display (xvfb on headless servers).
        self._headless = headless
        self._playwright: Any | None = None
        self._browser: Any | None = None
        self._page: Any | None = None

    async def _ensure_page(self) -> Any:
        if self._page is not None:
            return self._page
        self._playwright = await async_playwright().start()
        self._browser = await self._playwright.chromium.launch(
            headless=self._headless,
            args=["--no-sandbox", "--disable-blink-features=AutomationControlled"],
        )
        self._page = await self._browser.new_page(
            user_agent=UA,
            locale="es-MX",
            viewport={"width": 1366, "height": 768},
        )
        await self._page.add_init_script(
            "Object.defineProperty(navigator, 'webdriver', {get: () => undefined})"
        )
        return self._page

    async def authenticate(self) -> None:
        # Liverpool renders public pages without authentication; nothing to do.
        return None

    async def get_categories(self) -> list[CategoryInfo]:
        page = await self._ensure_page()
        await self._goto(page, HOME_URL)

        links = await page.eval_on_selector_all(
            "a[href*='/tienda/'][href*='catst']",
            "els => els.map(e => ({href: e.href, text: (e.innerText || '').trim()}))",
        )
        if not links:
            raise LiverpoolStructureError(
                "Liverpool home: no category links (a[href*='/tienda/'][href*='catst']) found"
            )

        seen: dict[str, str] = {}
        for link in links:
            match = re.search(r"/tienda/([^/]+)/catst(\d+)", link["href"])
            if match and match.group(2) not in seen:
                # external_id carries the full path so get_items can rebuild the URL
                # with its slug: /tienda/{category}/catst{id}.
                seen[match.group(2)] = f"/tienda/{match.group(1)}/catst{match.group(2)}"
        await self._polite_sleep()
        return [CategoryInfo(external_id=path, name=name) for path, name in seen.items()]

    async def get_items(self, category_id: str, limit: int = 100, offset: int = 0) -> list[NormalizedProduct]:
        if offset > 0:
            raise NotImplementedError("Liverpool pagination is not implemented; offset must be 0")
        page = await self._ensure_page()
        if category_id.startswith(SEARCH_PREFIX):
            return await self._search(page, category_id.removeprefix(SEARCH_PREFIX), limit)
        # category_id is the full path captured in get_categories: /tienda/{slug}/catst{id}.
        # ?showPLP forces the product grid on categories that default to a brand landing
        # page (verified on relojes/bolsas); harmless elsewhere. Liverpool paginates with
        # /page-{n} (verified: relojes/catst14457077 shows pages 1-6).
        items: list[NormalizedProduct] = []
        seen: set[str] = set()
        for n in range(1, limit // 50 + 2):
            url = f"{BASE_URL}{category_id}"
            if n > 1:
                url += f"/page-{n}"
            url += "?showPLP="
            await self._goto(page, url)
            # Some category grids lazy-load below the fold; scroll to trigger them.
            await page.mouse.wheel(0, 6000)
            await page.wait_for_selector("a[data-testid$='-card-card-link']", timeout=30000)

            html = await page.content()
            try:
                batch = [p for p in parse_listing_html(html) if not p.is_sponsored]
            except LiverpoolStructureError:
                if items:
                    break
                raise
            fresh = [p for p in batch if p.external_id not in seen]
            for p in fresh:
                seen.add(p.external_id)
            items.extend(fresh)
            await self._polite_sleep()

            if not fresh or len(items) >= limit:
                break
        return items[:limit]

    async def _search(self, page: Any, query: str, limit: int) -> list[NormalizedProduct]:
        # Only the first results page: search pagination has not been verified.
        await self._goto(page, f"{BASE_URL}/tienda?s={quote_plus(query)}")
        await page.mouse.wheel(0, 6000)
        await page.wait_for_selector("a[data-testid$='-card-card-link']", timeout=30000)
        products = parse_listing_html(await page.content())
        await self._polite_sleep()
        return [p for p in products if not p.is_sponsored][:limit]

    async def get_item_detail(self, external_id: str) -> NormalizedProduct | None:
        page = await self._ensure_page()
        response = await self._goto(page, f"{BASE_URL}/tienda/pdp/_/{external_id}")
        if response is not None and response.status in (404, 410):
            return None
        await page.wait_for_selector("[data-testid='discounted']", timeout=30000)
        return parse_pdp_html(await page.content())

    async def _goto(self, page: Any, url: str) -> Any | None:
        for attempt in range(MAX_RETRIES):
            try:
                response = await page.goto(url, wait_until="domcontentloaded", timeout=60000)
            except Exception as exc:  # noqa: BLE001 - network errors (timeout/DNS) must be retried
                logger.warning("Liverpool nav error for %s: %s", url, exc)
                response = None
            if response is None or response.status < 500:
                return response
            delay = 2**attempt + random.uniform(0, 1)
            logger.warning("Liverpool error %s, retry %d/%d after %.1fs", response.status, attempt + 1, MAX_RETRIES, delay)
            await asyncio.sleep(delay)
        raise RuntimeError(f"Liverpool unavailable after {MAX_RETRIES} retries: {url}")

    async def _polite_sleep(self) -> None:
        # Conservative rate limiting with jitter; robots.txt allows all agents.
        await asyncio.sleep(random.uniform(0.8, 1.6))

    async def close(self) -> None:
        if self._browser is not None:
            await self._browser.close()
        if self._playwright is not None:
            await self._playwright.stop()
        self._browser = None
        self._page = None
        self._playwright = None
