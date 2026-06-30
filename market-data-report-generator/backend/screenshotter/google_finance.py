"""
Google Finance + investing.com quote screenshotter.

Captures: India VIX, Bitcoin (BTC/INR), USD/INR, Brent Oil.
  - USD/INR and Brent Oil  -> Google Finance (renders reliably).
  - India VIX and Bitcoin   -> investing.com (Google Finance persistently serves its
    "discovery feed" instead of a quote card for the India VIX NSE index and for crypto,
    even across reloads — verified. investing.com renders both reliably, anchored on the
    real <h1> + live price via capture_investing_instrument, so the no-fallback rule holds).
Uses Playwright's clip parameter to capture just the quote/instrument region directly,
avoiding the full-page screenshot that caused headless-shell crashes.
"""
import asyncio
from screenshotter.base import BaseScreenshotter
from config.settings import PAGE_LOAD_TIMEOUT

# investing.com pages used for the two quotes Google Finance won't render as a card.
INVESTING_INDIA_VIX = "https://in.investing.com/indices/india-vix"
INVESTING_BITCOIN   = "https://in.investing.com/crypto/bitcoin/btc-inr"


class GoogleFinanceScreenshotter(BaseScreenshotter):

    async def _goto_and_wait(self, page, url: str):
        # networkidle ensures the quote's JS finishes — without it Google sometimes shows its
        # "discovery" landing feed instead of the quote (the cause of the wrong/500 USD-INR shot).
        try:
            await page.goto(url, wait_until="networkidle", timeout=PAGE_LOAD_TIMEOUT)
        except Exception:
            await page.goto(url, wait_until="domcontentloaded", timeout=PAGE_LOAD_TIMEOUT)
        await page.wait_for_timeout(3000)
        for btn_text in ["Accept all", "Reject all", "I agree"]:
            try:
                btn = page.locator(f'button:has-text("{btn_text}")').first
                if await btn.is_visible(timeout=1500):
                    await btn.click()
                    await page.wait_for_timeout(1000)
            except Exception:
                pass

    async def _quote_rendered(self, page) -> bool:
        """True only if the real quote card rendered (not Google Finance's discovery feed)."""
        try:
            # Quote pages show "Previous close"; the discovery feed shows "What's on your mind".
            for _ in range(6):
                txt = await page.evaluate("() => document.body.innerText")
                if ("Previous close" in txt or "Prev. close" in txt) and "What's on your mind" not in txt[:200]:
                    return True
                await page.wait_for_timeout(1500)
        except Exception:
            pass
        return False

    async def _screenshot_quote_card(self, page, path: str) -> bool:
        # Quote panel sits right of the sidebar (~x380). y=125 clears nav+breadcrumb.
        # height=465 frames the price + intraday chart + range/Overview but stops ABOVE the
        # "Related assets" strip that sits at the bottom of the card (was being captured).
        return await self.clipped_screenshot(page, path, x=380, y=125, width=850, height=465)

    # ------------------------------------------------------------------
    # Individual capture methods (no fallback — fail if the quote doesn't render)
    # ------------------------------------------------------------------

    async def _capture_quote(self, page, url: str, shot_id: str, label: str):
        await self._goto_and_wait(page, url)
        if not await self._quote_rendered(page):
            print(f"[ERROR] {label} quote did not render — FAILED (no fallback)")
            return None
        path = self.screenshot_path(shot_id)
        await self._screenshot_quote_card(page, path)
        print(f"[OK] {label} -> {path}")
        return path

    async def _goto_investing(self, page, url: str):
        await page.goto(url, wait_until="domcontentloaded", timeout=PAGE_LOAD_TIMEOUT)
        await page.wait_for_timeout(4000)

    async def capture_india_vix(self, page):
        # Google Finance serves its discovery feed for the India VIX NSE index, so use the
        # investing.com India VIX instrument page (real <h1> + live price; no fallback).
        await self._goto_investing(page, INVESTING_INDIA_VIX)
        path = self.screenshot_path("india_vix")
        ok = await self.capture_investing_instrument(page, path, height=520)
        if ok:
            print(f"[OK] India VIX (investing.com) -> {path}")
            return path
        print("[ERROR] India VIX did not render — FAILED (no fallback)")
        return None

    async def capture_bitcoin(self, page):
        # Google Finance serves its discovery feed for crypto, so use investing.com BTC/INR.
        await self._goto_investing(page, INVESTING_BITCOIN)
        path = self.screenshot_path("bitcoin")
        ok = await self.capture_investing_instrument(page, path, height=520)
        if ok:
            print(f"[OK] Bitcoin BTC/INR (investing.com) -> {path}")
            return path
        print("[ERROR] Bitcoin did not render — FAILED (no fallback)")
        return None

    async def capture_usd_inr(self, page):
        return await self._capture_quote(
            page, "https://www.google.com/finance/quote/USD-INR", "usd_inr", "USD/INR")

    async def capture_brent_oil(self, page):
        # BZW00 is Brent Crude on NYMEX
        return await self._capture_quote(
            page, "https://www.google.com/finance/quote/BZW00:NYMEX", "brent_oil", "Brent Oil")

    # ------------------------------------------------------------------
    # Main entry point
    # ------------------------------------------------------------------

    async def capture(self) -> dict:
        """
        Capture all 4 Google Finance screenshots — ONE TAB AT A TIME.

        Each quote opens a fresh page, captures, then closes the page before the next one
        opens. This keeps only a single tab rendering at any moment (bounded CPU/RAM, so a
        memory-tight machine doesn't spike), exactly the "open a tab, capture, close it,
        open the next" model.
        """
        results = {}
        # (shot_id, method, isolated?) — investing.com quotes use a FRESH isolated context each
        # (a fresh session avoids investing.com throttling the 2nd rapid navigation); Google
        # Finance quotes use a normal fresh tab. Either way: one tab open at a time.
        quote_methods = [
            ("usd_inr",   self.capture_usd_inr,   False),
            ("brent_oil", self.capture_brent_oil, False),
            ("india_vix", self.capture_india_vix, True),
            ("bitcoin",   self.capture_bitcoin,   True),
        ]
        for shot_id, method, isolated in quote_methods:
            if self.cancel_check():
                print(f"[INFO] Cancelled — skipping remaining quote: {shot_id}")
                results[shot_id] = None
                continue
            ctx = None
            if isolated:
                ctx, page = await self.new_isolated_page()
            else:
                page = await self.new_page()
            try:
                results[shot_id] = await method(page)
            except Exception as e:
                print(f"[ERROR] {shot_id} failed: {e!s:.100}")
                results[shot_id] = None
            finally:
                if ctx is not None:
                    await ctx.close()
                else:
                    await page.close()
            await asyncio.sleep(1)   # let the closed tab's renderer fully release before the next
        return results


# ------------------------------------------------------------------
# Standalone test runner
# ------------------------------------------------------------------
async def _test():
    async with GoogleFinanceScreenshotter() as s:
        results = await s.capture()
    print("\nResults:")
    for k, v in results.items():
        print(f"  {k}: {v}")

if __name__ == "__main__":
    asyncio.run(_test())
