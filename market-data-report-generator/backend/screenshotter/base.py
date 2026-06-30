import asyncio
import os
from abc import ABC, abstractmethod
from pathlib import Path
from playwright.async_api import async_playwright, Browser, BrowserContext, Page

from config.settings import (
    VIEWPORT_WIDTH, VIEWPORT_HEIGHT, DEVICE_SCALE_FACTOR,
    HEADLESS, PAGE_LOAD_TIMEOUT, SCREENSHOTS_DIR,
)


class BaseScreenshotter(ABC):
    """Base class for all screenshot modules. Manages browser lifecycle."""

    USER_AGENT = (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    )

    def __init__(self, output_dir: str = None):
        self.output_dir = output_dir or SCREENSHOTS_DIR
        os.makedirs(self.output_dir, exist_ok=True)
        self._playwright = None
        self._browser: Browser = None
        self._context: BrowserContext = None
        # cancel_check() -> bool. Modules that capture several shots in a loop check this
        # before each shot so a user "Stop" takes effect mid-module (not only between
        # modules). The pipeline injects the real check; default never cancels.
        self.cancel_check = lambda: False

    async def __aenter__(self):
        self._playwright = await async_playwright().start()
        # Use the full chrome.exe (not headless-shell) — headless-shell crashes on
        # Google Finance's heavy JS due to a known Windows rendering bug (0xe0000008).
        import os
        chrome_exe = os.path.join(
            os.environ.get("LOCALAPPDATA", ""),
            r"ms-playwright\chromium-1223\chrome-win64\chrome.exe"
        )
        # Memory-reduction flags — SAFE subset only. The real memory win comes from running
        # each generation in its own subprocess (frees all RAM on exit); aggressive per-renderer
        # caps (tiny V8 heap, single-process, no site-isolation) CRASH heavy pages like the
        # TradingView charts, so we deliberately omit them.
        mem_args = [
            "--disable-dev-shm-usage",          # don't use /dev/shm
            "--disable-gpu",                     # headless doesn't need GPU
            "--disable-extensions",
            "--disable-background-networking",
            "--disable-background-timer-throttling",
            "--disable-renderer-backgrounding",
        ]
        launch_kwargs = {"headless": HEADLESS, "timeout": 60000, "args": mem_args}
        if os.path.exists(chrome_exe):
            launch_kwargs["executable_path"] = chrome_exe
        self._browser = await self._playwright.chromium.launch(**launch_kwargs)
        self._context = await self._browser.new_context(
            viewport={"width": VIEWPORT_WIDTH, "height": VIEWPORT_HEIGHT},
            device_scale_factor=DEVICE_SCALE_FACTOR,
            user_agent=self.USER_AGENT,
            locale="en-US",
            timezone_id="Asia/Kolkata",
        )
        self._context.set_default_timeout(PAGE_LOAD_TIMEOUT)
        return self

    async def __aexit__(self, *args):
        if self._context:
            await self._context.close()
        if self._browser:
            await self._browser.close()
        if self._playwright:
            await self._playwright.stop()

    async def new_page(self) -> Page:
        """Open a fresh page in the shared browser context."""
        return await self._context.new_page()

    async def new_isolated_page(self):
        """
        Open a page in a BRAND-NEW browser context (fresh cookies/storage/fingerprint).
        Strongest defense against Cloudflare per-session blocking — each context looks
        like a separate browser. Returns (context, page); caller must close the context.
        """
        ctx = await self._browser.new_context(
            viewport={"width": VIEWPORT_WIDTH, "height": VIEWPORT_HEIGHT},
            device_scale_factor=DEVICE_SCALE_FACTOR,
            user_agent=self.USER_AGENT,
            locale="en-US",
            timezone_id="Asia/Kolkata",
        )
        ctx.set_default_timeout(PAGE_LOAD_TIMEOUT)
        page = await ctx.new_page()
        return ctx, page

    def screenshot_path(self, name: str) -> str:
        """Return absolute path for a screenshot file."""
        return str(Path(self.output_dir) / f"{name}.png")

    async def safe_screenshot(self, page: Page, selector: str, path: str) -> bool:
        """
        Try element-level screenshot first; fall back to full-page + crop.
        Returns True on success.
        """
        try:
            elem = page.locator(selector).first
            await elem.wait_for(state="visible", timeout=10000)
            await elem.screenshot(path=path)
            return True
        except Exception as e:
            print(f"[WARN] Element screenshot failed ({selector}): {e}")
            return False

    async def full_page_screenshot(self, page: Page, path: str) -> bool:
        """Capture the full viewport as a screenshot. Uses a generous timeout."""
        try:
            await page.screenshot(path=path, full_page=False, timeout=60000)
            return True
        except Exception as e:
            print(f"[WARN] Viewport screenshot failed: {e}")
            return False

    async def clipped_screenshot(self, page: Page, path: str,
                                  x: int, y: int, width: int, height: int) -> bool:
        """Capture a specific viewport region directly (avoids full-page font hang)."""
        try:
            await page.screenshot(
                path=path,
                clip={"x": x, "y": y, "width": width, "height": height},
                timeout=60000,
            )
            return True
        except Exception as e:
            print(f"[WARN] Clipped screenshot failed: {e}")
            return False

    async def capture_investing_instrument(self, page: Page, path: str,
                                            height: int = 520) -> bool:
        """
        Capture an investing.com instrument page (DXY, India bond, …) anchored on the real
        <h1> title element — so it always frames the LIVE title + price + ranges + chart for
        the current page (no blind fixed-coordinate fallback). Returns False (→ FAILED) if the
        instrument header never renders, so we never save a possibly-wrong region.
        """
        # Dismiss cookie/consent banners
        for selector in ['#onetrust-accept-btn-handler', 'button:has-text("Accept")']:
            try:
                btn = page.locator(selector).first
                if await btn.is_visible(timeout=1500):
                    await btn.click(); await page.wait_for_timeout(600); break
            except Exception:
                pass

        # Require the instrument header (h1) AND the live price to be present.
        try:
            await page.locator("h1").first.wait_for(state="visible", timeout=8000)
            await page.locator('[data-test="instrument-price-last"]').first.wait_for(
                state="visible", timeout=6000)
        except Exception:
            print("[WARN] investing.com instrument header/price not found — FAILED (no fallback)")
            return False

        # Hide sticky/fixed overlays so they don't cover the clip, then anchor on the h1.
        box = await page.evaluate("""
            () => {
                for (const el of document.querySelectorAll('*')) {
                    const pos = getComputedStyle(el).position;
                    if (pos === 'fixed' || pos === 'sticky') el.style.display = 'none';
                }
                const h1 = document.querySelector('h1');
                if (!h1) return null;
                h1.scrollIntoView({ block: 'start', behavior: 'instant' });
                // Anchor the left edge on the LEFTMOST of the title and the big price number —
                // on some pages (e.g. crypto) an icon indents the <h1> while the price reaches
                // further left, so anchoring on h1 alone clips the leading digit.
                let left = h1.getBoundingClientRect().left;
                const price = document.querySelector('[data-test="instrument-price-last"]');
                if (price) left = Math.min(left, price.getBoundingClientRect().left);
                return { left: Math.max(0, left + window.scrollX - 20) };
            }
        """)
        if box is None:
            return False
        await page.wait_for_timeout(800)
        x = int(box["left"])
        width = min(1120, 1920 - x)
        return await self.clipped_screenshot(page, path, x=x, y=0, width=width, height=height)

    @abstractmethod
    async def capture(self, *args, **kwargs) -> dict:
        """
        Capture one or more screenshots.
        Must return a dict mapping screenshot_id -> file_path.
        """
