"""
Gold & Silver screenshotter.
Source: goodreturns.in/gold-rates/  and  /silver-rates/

NOTE: goldprice.org (the originally-specified source) returns HTTP 403 Forbidden and
blocks automated access at the network level (confirmed 2026-06-25 — 403 on every request
even with full browser headers). Per user decision, goodreturns.in is used instead — it
serves reliable Indian gold & silver rates and does not block automation.
"""
import asyncio
from screenshotter.base import BaseScreenshotter
from config.settings import PAGE_LOAD_TIMEOUT

GOLD_URL = "https://www.goodreturns.in/gold-rates/"


class GoldPriceScreenshotter(BaseScreenshotter):

    async def _goto_and_wait(self, page, url: str):
        await page.goto(url, wait_until="domcontentloaded", timeout=PAGE_LOAD_TIMEOUT)
        await page.wait_for_timeout(4000)
        for selector in ['button:has-text("Accept")', '#cookieConsentAccept',
                         'button:has-text("OK")', 'button:has-text("AGREE")',
                         '[aria-label="Close"]']:
            try:
                btn = page.locator(selector).first
                if await btn.is_visible(timeout=1500):
                    await btn.click()
                    await page.wait_for_timeout(600)
                    break
            except Exception:
                pass

    async def capture_gold_silver(self, page) -> str:
        path = self.screenshot_path("gold_silver")
        await self._goto_and_wait(page, GOLD_URL)

        # goodreturns gold-rates page: the main rate table is class "gold_silver_table"
        # or "gr-table". Try element screenshot of the gold price table.
        for selector in ['table.gold_silver_table', 'table.gr-table',
                         'div.gold_silver_table', 'table.table_data']:
            try:
                el = page.locator(selector).first
                if await el.is_visible(timeout=3000):
                    await el.scroll_into_view_if_needed()
                    await page.wait_for_timeout(600)
                    await el.screenshot(path=path)
                    print(f"[OK] Gold & Silver ({selector}) -> {path}")
                    return path
            except Exception:
                pass

        # NO FALLBACK: gold rate table not found — fail instead of a blind clip.
        print("[ERROR] Gold & Silver rate table not found — FAILED (no fallback)")
        return None

    async def capture(self) -> dict:
        results = {}
        page = await self.new_page()
        try:
            results["gold_silver"] = await self.capture_gold_silver(page)
        finally:
            await page.close()
        return results


async def _test():
    async with GoldPriceScreenshotter() as s:
        results = await s.capture()
    for k, v in results.items():
        print(f"  {k}: {v}")

if __name__ == "__main__":
    asyncio.run(_test())
