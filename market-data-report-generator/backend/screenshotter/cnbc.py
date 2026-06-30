"""
CNBC screenshotter — US 10-Year Treasury Yield.
"""
import asyncio
from screenshotter.base import BaseScreenshotter
from config.settings import PAGE_LOAD_TIMEOUT


class CNBCScreenshotter(BaseScreenshotter):

    async def _goto_and_wait(self, page, url: str):
        await page.goto(url, wait_until="domcontentloaded", timeout=PAGE_LOAD_TIMEOUT)
        await page.wait_for_timeout(5000)
        for selector in [
            'button:has-text("Accept")',
            'button:has-text("I Accept")',
            '#onetrust-accept-btn-handler',
        ]:
            try:
                btn = page.locator(selector).first
                if await btn.is_visible(timeout=2000):
                    await btn.click()
                    await page.wait_for_timeout(1000)
                    break
            except Exception:
                pass

    async def capture_us_bond_yield(self, page) -> str:
        from config.settings import DEVICE_SCALE_FACTOR
        path = self.screenshot_path("us_bond_yield")
        url = "https://www.cnbc.com/quotes/US10Y"
        await self._goto_and_wait(page, url)

        # Wait longer for chart to fully render (grey placeholders → real chart)
        await page.wait_for_timeout(4000)
        # Clip: left half of page, skip nav+ad (~130px), capture quote strip + chart
        await self.clipped_screenshot(page, path, x=0, y=130, width=960, height=600)

        print(f"[OK] US Bond Yield -> {path}")
        return path

    async def capture(self) -> dict:
        results = {}
        page = await self.new_page()
        try:
            results["us_bond_yield"] = await self.capture_us_bond_yield(page)
        finally:
            await page.close()
        return results


async def _test():
    async with CNBCScreenshotter() as s:
        results = await s.capture()
    for k, v in results.items():
        print(f"  {k}: {v}")

if __name__ == "__main__":
    asyncio.run(_test())
