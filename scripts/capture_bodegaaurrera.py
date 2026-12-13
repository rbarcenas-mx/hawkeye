"""Capture Bodega Aurrera pages for building the adapter.

Run on your machine (residential IP, headed Chromium) and commit the HTML:
    python scripts/capture_bodegaaurrera.py
Saves to tests/contract/fixtures/ba_category_page.html and ba_pdp_page.html.
"""

import asyncio
import sys
from pathlib import Path

from playwright.async_api import async_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

FIXTURES = Path(__file__).resolve().parent.parent / "tests" / "contract" / "fixtures"
HOME = "https://www.bodegaaurrera.com.mx/"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36"


async def main() -> None:
    FIXTURES.mkdir(parents=True, exist_ok=True)
    pw = await async_playwright().start()
    browser = await pw.chromium.launch(
        headless=False, args=["--disable-blink-features=AutomationControlled"]
    )
    page = await browser.new_page(user_agent=UA, locale="es-MX", viewport={"width": 1366, "height": 768})
    await page.add_init_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")

    async def _wait_real_page(timeout_s: int = 90) -> str:
        # Akamai intermittently shows "Verify Your Identity". The browser is headed:
        # solve the challenge manually if it appears. Poll until the real page loads.
        for _ in range(timeout_s):
            title = await page.title()
            if "Verify Your Identity" not in title:
                return title
            await page.wait_for_timeout(1000)
        raise RuntimeError("Still stuck on the Akamai challenge after %ss" % timeout_s)

    await page.goto(HOME, wait_until="domcontentloaded", timeout=60000)
    await page.wait_for_timeout(5000)
    print("home title:", await _wait_real_page())
    (FIXTURES / "ba_home.html").write_text(await page.content(), encoding="utf-8")

    # Heuristic: find the first department link and open it (a product grid).
    category_url = await page.eval_on_selector(
        "a[href*='/browse/']",
        "(el) => el.href || null",
    )
    if category_url:
        await page.goto(category_url, wait_until="domcontentloaded", timeout=60000)
        await page.wait_for_timeout(5000)
        await page.mouse.wheel(0, 3000)
        await page.wait_for_timeout(2000)
        print("category url:", category_url, "title:", await _wait_real_page())
        (FIXTURES / "ba_category_page.html").write_text(await page.content(), encoding="utf-8")

        # Capture a product detail page if a product card link exists.
        product_url = await page.eval_on_selector(
            "a[href*='/p/']",
            "(el) => el.href || null",
        )
        if product_url:
            await page.goto(product_url, wait_until="domcontentloaded", timeout=60000)
            await page.wait_for_timeout(4000)
            print("pdp url:", product_url, "title:", await _wait_real_page())
            (FIXTURES / "ba_pdp_page.html").write_text(await page.content(), encoding="utf-8")

    await browser.close()
    print("saved under", FIXTURES)


asyncio.run(main())