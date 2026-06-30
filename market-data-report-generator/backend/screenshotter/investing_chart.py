"""
Investing.com TradingView chart screenshotter.
Captures: Nifty 50 (Daily, 15min, 5min) and Bank Nifty (Daily, 15min).

Key design decisions:
- Each chart/timeframe uses a FRESH PAGE to avoid Cloudflare blocking on repeated navigation.
- Interval is set via URL parameter (?interval=D/15/5) rather than clicking the dropdown.
- Candlestick is set via toolbar click once per page load.
- Fullscreen → capture → Escape per screenshot.
"""
import asyncio
from screenshotter.base import BaseScreenshotter
from config.settings import PAGE_LOAD_TIMEOUT

NIFTY_BASE     = "https://in.investing.com/indices/s-p-cnx-nifty-advanced-chart"
BANKNIFTY_BASE = "https://in.investing.com/indices/bank-nifty-advanced-chart"

# Interval dropdown button titles (confirmed from DOM): 1D, 15m, 5m
INTERVAL_BTN_TITLE = {"1D": "1D", "15min": "15m", "5min": "5m"}

CHART_TYPE_TITLES = ["Area", "Line", "Bars", "Heiken Ashi", "Hollow Candles", "Baseline", "Candles"]

BLOCKED_PHRASES = ["verify you are human", "performing security verification",
                   "cloudflare", "security check"]


class CloudflareBlockedError(Exception):
    pass


class InvestingChartScreenshotter(BaseScreenshotter):

    async def _is_blocked(self, page) -> bool:
        try:
            content = (await page.locator("body").inner_text(timeout=3000)).lower()
            title   = (await page.title()).lower()
            for phrase in BLOCKED_PHRASES:
                if phrase in content or phrase in title:
                    return True
        except Exception:
            pass
        return False

    async def _load_chart(self, page, url: str):
        """Navigate to chart URL and wait for the TradingView toolbar to appear.
        Raises CloudflareBlockedError if blocked OR if the toolbar never appears."""
        await page.goto(url, wait_until="domcontentloaded", timeout=PAGE_LOAD_TIMEOUT)
        await page.wait_for_timeout(4000)

        if await self._is_blocked(page):
            raise CloudflareBlockedError(f"Cloudflare on {url}")

        # Dismiss cookie banners
        for sel in ['#onetrust-accept-btn-handler', 'button:has-text("Accept")']:
            try:
                btn = page.locator(sel).first
                if await btn.is_visible(timeout=1500):
                    await btn.click(); await page.wait_for_timeout(800)
                    break
            except Exception:
                pass

        await page.evaluate("window.scrollTo(0, 500)")
        await page.wait_for_timeout(2500)

        # Wait for chart toolbar. If it never appears, treat as blocked — do NOT save a bad shot.
        try:
            await page.locator("button[title='Interval']").first.wait_for(
                state="visible", timeout=20000)
            await page.wait_for_timeout(500)
        except Exception:
            raise CloudflareBlockedError(
                f"Chart toolbar never appeared on {url} (likely Cloudflare/blocked)")

    async def _set_interval(self, page, timeframe: str) -> bool:
        """Open the Interval dropdown and click the target interval button (1D/15m/5m)."""
        target_title = INTERVAL_BTN_TITLE[timeframe]
        try:
            # Check current interval — the Interval button text shows it
            interval_btn = page.locator("button[title='Interval']").first
            current = (await interval_btn.inner_text()).strip()
            if current == target_title:
                return True
            await interval_btn.click(force=True)
            await page.wait_for_timeout(1000)
            # Click the target interval button by its exact title
            item = page.locator(f"button[title='{target_title}']").first
            await item.wait_for(state="visible", timeout=4000)
            await item.click(force=True)
            await page.wait_for_timeout(1500)
            return True
        except Exception as e:
            print(f"[WARN] Could not set interval {timeframe}: {e!s:.80}")
            return False

    async def _switch_to_candlestick(self, page) -> bool:
        # The first chart of a run has a cold TradingView toolbar that renders slowly, so the
        # chart-type button can take >5s. Retry a few times with a generous wait.
        titles = ", ".join(f"button[title='{t}']" for t in CHART_TYPE_TITLES)
        for attempt in range(3):
            try:
                btn = page.locator(titles).first
                await btn.wait_for(state="visible", timeout=10000)
                if await btn.get_attribute("title") == "Candles":
                    return True
                await btn.click(force=True)
                await page.wait_for_timeout(800)
                # Dropdown: "Candles" is a <button> containing a <span>Candles</span>.
                clicked = await page.evaluate("""
                    () => {
                        const btns = [...document.querySelectorAll('button')];
                        const target = btns.find(b => {
                            const span = b.querySelector('span');
                            return span && span.textContent.trim() === 'Candles';
                        });
                        if (target) { target.click(); return true; }
                        return false;
                    }
                """)
                await page.wait_for_timeout(800)
                if clicked:
                    return True
                # dropdown not ready yet — close it and retry
                await page.keyboard.press("Escape")
                await page.wait_for_timeout(1000)
            except Exception as e:
                print(f"[WARN] Candles switch attempt {attempt+1} failed: {e!s:.60}")
                await page.wait_for_timeout(1500)
        print("[WARN] Could not switch to Candles after retries")
        return False

    async def _capture_fullscreen(self, page, path: str) -> bool:
        """Hide watchlist, enter fullscreen, capture, exit. Retries the fullscreen toggle
        (the first chart / Bank Nifty toolbar can render slowly). Returns False (FAILED) if
        fullscreen never engages — we don't save a non-fullscreen fallback."""
        # Close any open chart-type / interval dropdown that may overlap the toolbar, so the
        # Fullscreen button is reachable.
        try:
            await page.keyboard.press("Escape")
            await page.wait_for_timeout(400)
            await page.mouse.click(400, 400)   # click chart body to dismiss popovers
            await page.wait_for_timeout(400)
        except Exception:
            pass

        # Hide right panel
        try:
            hide = page.locator("button[title='Hide right panel']").first
            if await hide.is_visible(timeout=3000):
                await hide.click(); await page.wait_for_timeout(800)
        except Exception:
            pass

        for attempt in range(3):
            try:
                # Click the Fullscreen button via JS (robust against visibility/overlap quirks).
                clicked = await page.evaluate("""
                    () => {
                        const b = document.querySelector("button[title='Fullscreen']")
                              || [...document.querySelectorAll('button')].find(x => /fullscreen/i.test(x.title||''));
                        if (b) { b.click(); return true; }
                        return false;
                    }
                """)
                if not clicked:
                    await page.wait_for_timeout(2500)   # toolbar may still be rendering
                    raise RuntimeError("fullscreen button not found yet")
                await page.wait_for_timeout(2800)
                # Confirm fullscreen actually engaged: the chart canvas should fill ~the viewport.
                engaged = await page.evaluate("""
                    () => {
                        const cv = document.querySelector('canvas');
                        if (!cv) return true;  // can't verify → assume ok
                        const r = cv.getBoundingClientRect();
                        return r.width > window.innerWidth * 0.8 && r.height > window.innerHeight * 0.6;
                    }
                """)
                if not engaged and attempt < 2:
                    # toggle didn't take — exit and retry
                    await page.keyboard.press("Escape"); await page.wait_for_timeout(1200)
                    continue
                ok = await self.clipped_screenshot(page, path, x=0, y=0, width=1920, height=1080)
                await page.keyboard.press("Escape"); await page.wait_for_timeout(800)
                return ok
            except Exception as e:
                print(f"[WARN] Fullscreen attempt {attempt+1} failed: {e!s:.50}")
                await page.wait_for_timeout(1200)
        print("[ERROR] Chart fullscreen did not engage — FAILED (no fallback)")
        return False

    async def _capture_one(self, base_url: str, timeframe: str, shot_id: str) -> str | None:
        """Open a fresh ISOLATED browser context per chart — strongest Cloudflare defense."""
        path = self.screenshot_path(shot_id)
        ctx, page = await self.new_isolated_page()
        try:
            await self._load_chart(page, base_url)
            await self._switch_to_candlestick(page)
            await self._set_interval(page, timeframe)
            ok = await self._capture_fullscreen(page, path)
            if not ok:
                print(f"[ERROR] {shot_id} failed (fullscreen not engaged) — no fallback", flush=True)
                return None
            print(f"[OK] {shot_id} ({timeframe}) -> {path}", flush=True)
            return path
        except CloudflareBlockedError as e:
            print(f"[ERROR] {shot_id} blocked: {e!s:.80}", flush=True)
            return None
        except Exception as e:
            print(f"[ERROR] {shot_id} failed: {e!s:.100}", flush=True)
            return None
        finally:
            await ctx.close()

    async def capture(self) -> dict:
        results = {}
        charts = [
            (NIFTY_BASE,     "1D",    "nifty_daily"),
            (NIFTY_BASE,     "15min", "nifty_15min"),
            (NIFTY_BASE,     "5min",  "nifty_5min"),
            (BANKNIFTY_BASE, "1D",    "banknifty_daily"),
            (BANKNIFTY_BASE, "15min", "banknifty_15min"),
        ]
        for base_url, timeframe, shot_id in charts:
            # Responsive cancel: if the user pressed Stop, don't start any more chart captures.
            if self.cancel_check():
                print(f"[INFO] Cancelled — skipping remaining chart: {shot_id}", flush=True)
                results[shot_id] = None
                continue
            result = await self._capture_one(base_url, timeframe, shot_id)
            if result is None and not self.cancel_check():
                # One quick retry with a brand-new isolated context (no long sleep)
                print(f"[INFO] Retrying {shot_id} with fresh context...", flush=True)
                await asyncio.sleep(5)
                result = await self._capture_one(base_url, timeframe, shot_id)
            results[shot_id] = result
            await asyncio.sleep(5)
        return results


async def _test():
    async with InvestingChartScreenshotter() as s:
        r = await s.capture()
    print("\nResults:")
    for k, v in r.items():
        print(f"  {k}: {v}")

if __name__ == "__main__":
    asyncio.run(_test())
