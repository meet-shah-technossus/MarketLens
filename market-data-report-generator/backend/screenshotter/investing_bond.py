"""
Investing.com screenshotter — India 10-Year Bond Yield.
Crops to the instrument header + summary section (removes nav/ads).
"""
import asyncio
from screenshotter.base import BaseScreenshotter
from config.settings import PAGE_LOAD_TIMEOUT


class InvestingBondScreenshotter(BaseScreenshotter):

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

    async def capture_india_bond_yield(self, page) -> str | None:
        path = self.screenshot_path("india_bond_yield")
        url = "https://www.investing.com/rates-bonds/india-10-year-bond-yield"
        await self._goto_and_wait(page, url)

        # Element-anchored capture of the live instrument header + yield + chart.
        # No blind fallback: if the header doesn't render, return None (FAILED).
        ok = await self.capture_investing_instrument(page, path, height=520)
        if ok:
            print(f"[OK] India Bond Yield -> {path}")
            return path
        print("[ERROR] India Bond Yield capture failed (no fallback)")
        return None

    async def capture(self) -> dict:
        results = {}
        page = await self.new_page()
        try:
            results["india_bond_yield"] = await self.capture_india_bond_yield(page)
        finally:
            await page.close()
        return results


async def _test():
    async with InvestingBondScreenshotter() as s:
        results = await s.capture()
    for k, v in results.items():
        print(f"  {k}: {v}")

if __name__ == "__main__":
    asyncio.run(_test())
