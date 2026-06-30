"""
DXY (US Dollar Index) screenshotter.
Source: investing.com/indices/usdollar  (MarketWatch was blocked by anti-bot)
Crops to the instrument header + chart section.
"""
import asyncio
from screenshotter.base import BaseScreenshotter
from config.settings import PAGE_LOAD_TIMEOUT


class MarketWatchScreenshotter(BaseScreenshotter):
    """Kept class name for pipeline compatibility; source is now investing.com."""

    async def _goto_and_wait(self, page, url: str):
        await page.goto(url, wait_until="domcontentloaded", timeout=PAGE_LOAD_TIMEOUT)
        await page.wait_for_timeout(4000)
        for selector in ['#onetrust-accept-btn-handler', 'button:has-text("Accept")']:
            try:
                btn = page.locator(selector).first
                if await btn.is_visible(timeout=2000):
                    await btn.click()
                    await page.wait_for_timeout(1000)
                    break
            except Exception:
                pass

    async def capture_dxy(self, page) -> str | None:
        path = self.screenshot_path("dxy")
        url = "https://www.investing.com/indices/usdollar"
        await self._goto_and_wait(page, url)

        # Element-anchored capture of the live instrument header + price + chart.
        # No blind fallback: if the header doesn't render, return None (FAILED).
        ok = await self.capture_investing_instrument(page, path, height=520)
        if ok:
            print(f"[OK] DXY -> {path}")
            return path
        print("[ERROR] DXY capture failed (no fallback)")
        return None

    async def capture(self) -> dict:
        results = {}
        page = await self.new_page()
        try:
            results["dxy"] = await self.capture_dxy(page)
        finally:
            await page.close()
        return results


async def _test():
    async with MarketWatchScreenshotter() as s:
        results = await s.capture()
    for k, v in results.items():
        print(f"  {k}: {v}")

if __name__ == "__main__":
    asyncio.run(_test())
