"""
NSE India screenshotter — Phase 3.
Captures:
  1. nse_market_breadth   — NSE homepage: Market Statistics + Market Turnover section
  2. nifty_option_chain   — Option chain, nearest monthly expiry, ATM row centered
  3. nifty_option_leaps   — Option chain, Dec 2026 long-dated expiry, ATM row centered
  4. nifty_futures        — Nifty futures derivatives page
  5. fii_dii              — FII/DII activity report tables
  6. nifty_pcr            — NSE Put-Call Ratio page

Bot detection: NSE India uses Cloudflare and its own challenge pages.
Detected by checking page title/body for known blocked-page phrases.
On detection: snapshot the blocked page, print a warning, skip gracefully.

Confirmed selectors from DOM diagnostics:
  - Expiry: <select id="expirySelect"> with options "30-Jun-2026", "29-Dec-2026" etc.
  - ATM: no CSS — find by strike value closest to spot price, scroll to center it
  - Market stats: scroll to h2[text=Market Statistics], then clip full viewport
"""
import asyncio
import re
from screenshotter.base import BaseScreenshotter
from config.settings import PAGE_LOAD_TIMEOUT, SCREENSHOTS_DIR

NSE_HOME      = "https://www.nseindia.com"
NSE_OC        = "https://www.nseindia.com/option-chain"
NSE_FUTURES   = "https://www.nseindia.com/get-quotes/derivatives?symbol=NIFTY"
NSE_FII_DII   = "https://www.nseindia.com/reports/fii-dii"
# PCR OI + PCR Volume tables (matches the reference PDF format) — IndiaInfoline / IIFL.
NSE_PCR       = "https://www.indiainfoline.com/markets/derivatives/put-call-ratio"

BLOCKED_PHRASES = [
    "verify you are human",
    "access denied",
    "403 forbidden",
    "enable javascript",
    "checking your browser",
    "ddos protection",
    "one more step",
    "please complete the security check",
]


class NSEBlockedError(Exception):
    pass


class NSEScreenshotter(BaseScreenshotter):

    # ------------------------------------------------------------------ #
    #  Bot detection                                                       #
    # ------------------------------------------------------------------ #

    async def _is_blocked(self, page) -> bool:
        """Return True if the page is showing a bot/challenge screen."""
        try:
            title = (await page.title()).lower()
            body  = (await page.locator("body").inner_text(timeout=3000)).lower()
            for phrase in BLOCKED_PHRASES:
                if phrase in title or phrase in body:
                    return True
        except Exception:
            pass
        return False

    async def _goto_nse(self, page, url: str, wait_ms: int = 5000):
        """Navigate to an NSE URL, wait, then check for bot challenge. Retries once on network error."""
        import os
        for attempt in range(2):
            try:
                await page.goto(url, wait_until="domcontentloaded", timeout=PAGE_LOAD_TIMEOUT)
                break
            except Exception as e:
                err = str(e)
                if "ERR_HTTP2_PROTOCOL_ERROR" in err or "ERR_CONNECTION_RESET" in err:
                    if attempt == 0:
                        print(f"[WARN] Network error on {url}, retrying in 8s...")
                        await page.wait_for_timeout(8000)
                        continue
                raise NSEBlockedError(f"Navigation failed for {url}: {err[:100]}")
        await page.wait_for_timeout(wait_ms)
        if await self._is_blocked(page):
            snap = os.path.join(SCREENSHOTS_DIR, "_nse_blocked.png")
            await self.clipped_screenshot(page, snap, x=0, y=0, width=1920, height=1080)
            raise NSEBlockedError(f"NSE bot challenge on {url} — snapshot: {snap}")
        await self._dismiss_banners(page)

    async def _dismiss_banners(self, page):
        for selector in [
            '#onetrust-accept-btn-handler',
            'button:has-text("Accept")',
            'button:has-text("Got it")',
            '[aria-label="Close"]',
        ]:
            try:
                btn = page.locator(selector).first
                if await btn.is_visible(timeout=1000):
                    await btn.click()
                    await page.wait_for_timeout(300)
            except Exception:
                pass

    # ------------------------------------------------------------------ #
    #  1. Market Breadth                                                   #
    # ------------------------------------------------------------------ #

    async def capture_market_breadth(self, page) -> str:
        path = self.screenshot_path("nse_market_breadth")
        print("[INFO] Capturing NSE Market Breadth...")
        await self._goto_nse(page, NSE_HOME, wait_ms=5000)

        # Scroll so the Market Statistics SECTION starts just below the sticky nav.
        # Anchor on the h2, but leave ~120px headroom so the sticky header doesn't cover
        # the Stocks Traded / Advances / Declines / Unchanged row at the top of the section.
        # Frame the "Market Statistics" + "Market Turnover" breadth block and STOP before the
        # "Market Snapshot" (Gainers/Losers) section. Hide the sticky NSE nav first (so it
        # doesn't overlay the heading — and the reference capture has no nav anyway), then
        # scroll the Market Statistics heading to the top with a little headroom.
        ok = await page.evaluate(r"""
            () => {
                for (const el of document.querySelectorAll('*')) {
                    const pos = getComputedStyle(el).position;
                    if (pos === 'fixed' || pos === 'sticky') el.style.position = 'static';
                }
                const all = [...document.querySelectorAll('h1,h2,h3,h4')];
                const stats = all.find(e => /Market Statistics/i.test((e.textContent||'').trim()));
                if (!stats) return false;
                stats.scrollIntoView({ block: 'start', behavior: 'instant' });
                window.scrollBy(0, -90);   // headroom so the section heading + a clean top margin show
                return true;
            }
        """)
        # NO FALLBACK: if the Market Statistics section isn't present, fail.
        if not ok:
            print("[ERROR] Market Statistics section not found — FAILED (no fallback)")
            return None
        await page.wait_for_timeout(1200)

        # Measure where "Market Snapshot" sits in the viewport and clip just above it; the
        # Statistics + Turnover block is ~520px tall, so default to 560 if Snapshot isn't found.
        snap_vp = await page.evaluate(r"""
            () => {
                for (const e of document.querySelectorAll('h1,h2,h3,h4,div,span')) {
                    if (/Market Snapshot/i.test((e.textContent||'').trim())) {
                        const t = e.getBoundingClientRect().top;
                        if (t > 200 && t < 1080) return Math.round(t);
                    }
                }
                return null;
            }
        """)
        height = (snap_vp - 10) if snap_vp else 560
        height = max(360, min(height, 1080))
        await self.clipped_screenshot(page, path, x=0, y=0, width=1920, height=height)
        print(f"[OK] NSE Market Breadth (Statistics + Turnover, h={height}) -> {path}")
        return path

    # ------------------------------------------------------------------ #
    #  2 & 3. Option Chain                                                #
    # ------------------------------------------------------------------ #

    async def _get_nifty_spot(self, page) -> float:
        """Return Nifty 50 spot price from the option chain page header."""
        try:
            val = await page.evaluate(r"""
                () => {
                    // The underlying index text is in the page — find a 5-digit number 20000-30000
                    const text = document.body.innerText;
                    const matches = text.match(/\b(2[0-9],\d{3}\.\d{2})\b/g);
                    if (matches && matches.length > 0) {
                        return parseFloat(matches[0].replace(/,/g, ''));
                    }
                    return null;
                }
            """)
            if val:
                return float(val)
        except Exception:
            pass
        return 24000.0

    async def _center_atm_row(self, page, spot: float) -> bool:
        """
        Scroll so the ATM strike row is centred in the viewport.
        Identifies the STRIKE column (the column whose values are a monotonic ladder of
        round 50/100-point numbers), finds the ATM row there, then clamps the scroll so it
        never goes past the table — preventing the page from scrolling into the footer/notes.
        """
        atm = round(spot / 50) * 50
        print(f"[INFO] Centering ATM strike {atm} (spot={spot:.2f})")
        result = await page.evaluate(f"""
            (atm) => {{
                // The option chain has multiple tables — pick the one with the MOST data rows
                // (the option chain itself has ~150 rows of strikes).
                const tables = [...document.querySelectorAll('table')];
                if (!tables.length) return {{ found: false, reason: 'no table' }};
                let table = null, maxRows = 0;
                for (const t of tables) {{
                    const n = [...t.querySelectorAll('tbody tr')].filter(r => r.querySelectorAll('td').length > 5).length;
                    if (n > maxRows) {{ maxRows = n; table = t; }}
                }}
                if (!table) return {{ found: false, reason: 'no data table' }};
                const rows = [...table.querySelectorAll('tbody tr')].filter(r => r.querySelectorAll('td').length > 5);
                if (!rows.length) return {{ found: false, reason: 'no rows' }};

                // Determine the STRIKE column index: the column where most rows hold a
                // round multiple of 50 in the 15000-35000 range (Nifty strike range).
                const colCount = rows[0].querySelectorAll('td').length;
                let bestCol = -1, bestScore = 0;
                for (let c = 0; c < colCount; c++) {{
                    let score = 0;
                    for (const r of rows) {{
                        const cells = r.querySelectorAll('td');
                        if (c >= cells.length) continue;
                        const v = parseInt(cells[c].textContent.trim().replace(/,/g, ''));
                        if (v >= 15000 && v <= 35000 && v % 50 === 0) score++;
                    }}
                    if (score > bestScore) {{ bestScore = score; bestCol = c; }}
                }}
                if (bestCol < 0) return {{ found: false, reason: 'no strike column' }};

                // Find the row whose strike-column value is closest to ATM.
                let bestRow = null, bestDiff = Infinity, bestStrike = null;
                for (const r of rows) {{
                    const cells = r.querySelectorAll('td');
                    if (bestCol >= cells.length) continue;
                    const v = parseInt(cells[bestCol].textContent.trim().replace(/,/g, ''));
                    if (!(v >= 15000 && v <= 35000)) continue;
                    const diff = Math.abs(v - atm);
                    if (diff < bestDiff) {{ bestDiff = diff; bestRow = r; bestStrike = v; }}
                }}
                if (!bestRow) return {{ found: false, reason: 'no atm row' }};

                // Compute desired scroll to center the row, then CLAMP within table bounds.
                const rowRect = bestRow.getBoundingClientRect();
                const tableRect = table.getBoundingClientRect();
                const rowAbsTop = window.scrollY + rowRect.top;
                const tableAbsTop = window.scrollY + tableRect.top;
                const tableAbsBottom = tableAbsTop + table.offsetHeight;
                const vh = window.innerHeight;

                let target = rowAbsTop - vh / 2;
                // Never scroll above the table start, nor past (table bottom - viewport).
                const maxScroll = Math.max(0, tableAbsBottom - vh);
                const minScroll = Math.max(0, tableAbsTop - 80);  // keep table header visible-ish
                target = Math.min(Math.max(target, minScroll), maxScroll);

                window.scrollTo({{ top: Math.max(0, target), behavior: 'instant' }});
                return {{ found: true, strike: bestStrike, strikeCol: bestCol, scrolledTo: Math.round(target) }};
            }}
        """, atm)
        await page.wait_for_timeout(800)
        if result and result.get("found"):
            print(f"[INFO] ATM centered: {result}")
            return True
        print(f"[WARN] ATM row not found: {result}")
        return False

    async def _install_leaps_expiry_route(self, page, shot_id: str):
        """
        Make NSE's option-chain SPA load a LONG-DATED expiry on first render.

        NSE only allows ONE successful `option-chain-v3` data request per session — the one
        fired on initial load for the page's DEFAULT (nearest) expiry. Changing the expiry
        dropdown triggers a 2nd v3 request which NSE blocks, so the table just clears and never
        refills (this is why every non-nearest expiry failed).

        Workaround that stays entirely on nseindia.com: intercept the `option-chain-contract-info`
        response (which carries the expiryDates list the page uses to pick its default) and move
        the desired long-dated expiry to the FRONT. The page then treats it as the default and
        fetches+renders it via that single allowed v3 request — with the correct expiry shown in
        the dropdown. Returns a dict that will hold the chosen expiry once contract-info loads.
        """
        chosen = {"exp": None}

        async def handle_ci(route):
            try:
                resp = await route.fetch()
                j = await resp.json()
                exps = j.get("expiryDates", []) or []
                # Prefer a Dec-2026 expiry (the "Nifty Long Options" target); else furthest-dated.
                tgt = next((e for e in exps if "Dec" in e and "2026" in e), None)
                if not tgt and exps:
                    tgt = exps[-1]
                if tgt:
                    chosen["exp"] = tgt
                    j["expiryDates"] = [tgt] + [e for e in exps if e != tgt]
                    print(f"[INFO] Leaps: defaulting option chain to long-dated expiry {tgt}")
                await route.fulfill(response=resp, json=j)
            except Exception as e:
                print(f"[WARN] contract-info reorder failed ({e!s:.50}); continuing")
                await route.continue_()

        await page.route("**/api/option-chain-contract-info*", handle_ci)
        return chosen

    async def capture_option_chain(self, page, expiry_label: str, shot_id: str) -> str:
        path = self.screenshot_path(shot_id)
        print(f"[INFO] Option chain — {expiry_label}...")

        # Long-dated (leaps): force the SPA to default to the long-dated expiry on first load
        # (see _install_leaps_expiry_route). Monthly: just load the default nearest expiry.
        is_leaps = expiry_label != "monthly"
        if is_leaps:
            await self._install_leaps_expiry_route(page, shot_id)

        # NSE intermittently rate-limits / blocks the `option-chain-v3` data request (returns
        # empty), so the table can fail to populate on the first page-load. A full RELOAD starts
        # the SPA fresh and re-issues that one allowed v3 request (the leaps route re-applies on
        # reload too), so retry the load a few times before giving up.
        min_rows = 12 if is_leaps else 40   # far-dated chains legitimately have far fewer strikes
        rows_ready = False

        async def count_rows():
            return await page.evaluate("""
                () => {
                    let max = 0;
                    for (const t of document.querySelectorAll('table')) {
                        const c = [...t.querySelectorAll('tbody tr')].filter(r => r.querySelectorAll('td').length > 5).length;
                        if (c > max) max = c;
                    }
                    return max;
                }
            """)

        for attempt in range(3):
            if attempt > 0:
                # Fresh navigation (NOT reload): a reload serves contract-info from cache, so the
                # leaps reorder route never re-fires. A fresh goto re-runs the SPA from scratch,
                # re-firing the intercept and re-issuing the one allowed v3 data request.
                print(f"[INFO] Option chain empty — retrying load (attempt {attempt + 1}/3)…")
                await asyncio.sleep(5)  # let NSE's rate-limit window ease before re-fetching
            await self._goto_nse(page, NSE_OC, wait_ms=8000)

            # Wait for table rows
            try:
                await page.locator("table tbody tr").first.wait_for(state="visible", timeout=15000)
            except Exception:
                print("[WARN] Table rows not yet visible — continuing")
            await page.wait_for_timeout(1000)

            # Poll until the option-chain data table is populated (NO FALLBACK: real rows only).
            for _ in range(10):  # ~15s per attempt
                n = await count_rows()
                if n > min_rows:
                    rows_ready = True
                    print(f"[INFO] Option chain table ready ({n} rows)")
                    break
                await page.wait_for_timeout(1500)
            if rows_ready:
                break

        # NO FALLBACK: if the live option-chain table never populated, fail — never save a
        # blank/partial/stale capture.
        if not rows_ready:
            print("[ERROR] Option chain table did not populate — FAILED (no fallback)")
            return None

        # Both monthly and leaps frame identically: center the ATM strike row and clip the
        # viewport. (A leaps/long-dated chain is simply sparser — far-dated strikes are illiquid
        # — but the framing matches the monthly chain the same way.)
        spot = await self._get_nifty_spot(page)
        centered = await self._center_atm_row(page, spot)
        if not centered:
            # Table IS loaded (rows_ready) but the ATM row wasn't pinpointed — center on the
            # middle of the live data table (still the real, current chain, just framed at mid).
            await page.evaluate("""
                () => {
                    let best = null, max = 0;
                    for (const t of document.querySelectorAll('table')) {
                        const c = [...t.querySelectorAll('tbody tr')].filter(r => r.querySelectorAll('td').length > 5).length;
                        if (c > max) { max = c; best = t; }
                    }
                    if (best) {
                        const r = best.getBoundingClientRect();
                        window.scrollTo({ top: Math.max(0, window.scrollY + r.top + r.height/2 - window.innerHeight/2), behavior: 'instant' });
                    }
                }
            """)
            await page.wait_for_timeout(800)

        await self.clipped_screenshot(page, path, x=0, y=0, width=1920, height=1080)
        print(f"[OK] Option chain ({expiry_label}) -> {path}")
        return path

    # ------------------------------------------------------------------ #
    #  4. Nifty Futures                                                    #
    # ------------------------------------------------------------------ #

    async def _element_screenshot_bounded(self, page, selector: str, path: str,
                                           max_height: int = 1400) -> bool:
        """
        Element screenshot, but only if the element's rendered height is reasonable.
        NSE wrappers can be tens of thousands of px tall (whole page) — those produce
        unusable giant images, so we reject them and let the caller fall back to a clip.
        """
        try:
            el = page.locator(selector).first
            if not await el.is_visible(timeout=4000):
                return False
            box = await el.bounding_box()
            if not box:
                return False
            if box["height"] > max_height or box["width"] < 100:
                print(f"[INFO] {selector} too large ({box['width']:.0f}x{box['height']:.0f}) — skip element shot")
                return False
            await el.scroll_into_view_if_needed()
            await page.wait_for_timeout(500)
            await el.screenshot(path=path)
            return True
        except Exception:
            return False

    async def capture_nifty_futures(self, page) -> str:
        path = self.screenshot_path("nifty_futures")
        print("[INFO] Nifty Futures...")
        await self._goto_nse(page, NSE_FUTURES, wait_ms=8000)
        await page.wait_for_timeout(1500)

        # NSE redesigned this page: it no longer has "Order Book / Trade Information / Other
        # Information" panels. After selecting a futures contract it shows the NIFTY 50 header,
        # the contract tables (CONTRACT / LTP / CHNG / %CHNG for near/next/far expiries) and a
        # "TRADE INFO." detail panel (OPEN/HIGH/LOW/CLOSE/PREV CLOSE/LAST/VOLUME/VALUE/OI) plus
        # an intraday chart. Select the contract (any month: "Futures DD-Mon-YYYY") first.
        for sel in [
            r'text=/Futures \d{2}-\w{3}-\d{4}/',
            'a:has-text("Futures")',
        ]:
            try:
                el = page.locator(sel).first
                if await el.is_visible(timeout=2500):
                    await el.click()
                    await page.wait_for_timeout(3500)
                    break
            except Exception:
                pass

        # Neutralize sticky headers, then frame the contract detail + TRADE INFO. panel.
        await page.evaluate("""
            () => {
                for (const el of document.querySelectorAll('*')) {
                    const pos = getComputedStyle(el).position;
                    if (pos === 'fixed' || pos === 'sticky') el.style.position = 'static';
                }
            }
        """)
        await page.wait_for_timeout(300)

        box = await page.evaluate(r"""
            () => {
                const txt = el => (el.textContent || '').trim();
                const leaves = [...document.querySelectorAll('*')];
                const eq = s => leaves.filter(e => txt(e) === s);
                const cardOf = (el, up) => { let c = el; for (let i = 0; i < up && c.parentElement; i++) c = c.parentElement; return c; };
                const rb = el => { const r = el.getBoundingClientRect();
                    return { top: r.top + window.scrollY, bottom: r.top + window.scrollY + r.height,
                             left: r.left + window.scrollX, right: r.left + window.scrollX + r.width }; };
                const n50 = eq('NIFTY 50')[0];
                const ti  = eq('TRADE INFO.')[0];
                const ic  = eq('INTRADAY CHART')[0];
                if (!n50 || !ti) return null;          // contract detail didn't render
                let top = rb(n50).top;
                // Bottom = the lower of the TRADE INFO. card and the INTRADAY CHART card.
                let bottom = rb(cardOf(ti, 4)).bottom;
                if (ic) bottom = Math.max(bottom, rb(cardOf(ic, 4)).bottom);
                // Width = union of the contract tables sitting in [top, bottom].
                let left = Infinity, right = -Infinity;
                for (const t of document.querySelectorAll('table')) {
                    const r = t.getBoundingClientRect();
                    const aTop = r.top + window.scrollY;
                    if (r.width > 300 && r.width < 1900 && aTop > top - 40 && aTop < bottom) {
                        left = Math.min(left, r.left + window.scrollX);
                        right = Math.max(right, r.left + window.scrollX + r.width);
                    }
                }
                if (!isFinite(left)) { left = 150; right = 1760; }
                return { top, bottom, left, right };
            }
        """)

        if box:
            scroll_to = max(0, int(box["top"]) - 25)
            await page.evaluate(f"window.scrollTo(0, {scroll_to})")
            await page.wait_for_timeout(700)
            x = max(0, int(box["left"]) - 20)
            width = min(1920 - x, int(box["right"] - box["left"]) + 40)
            height = min(int(box["bottom"]) - scroll_to + 25, 1080)
            await self.clipped_screenshot(page, path, x=x, y=0, width=width, height=height)
            print(f"[OK] Nifty Futures (contract detail + TRADE INFO.) -> {path}")
            return path

        # NO FALLBACK: the contract detail (NIFTY 50 + TRADE INFO.) didn't render — fail.
        print("[ERROR] Nifty Futures contract detail not found — FAILED (no fallback)")
        return None

    # ------------------------------------------------------------------ #
    #  5. FII/DII                                                          #
    # ------------------------------------------------------------------ #

    async def capture_fii_dii(self, page) -> str:
        """
        Capture BOTH FII/DII tables (reference PDF shows two):
          #fiidiiTableNse  — FII/FPI & DII activity on NSE (Capital Market Segment)
          #fiidiiTable     — FII/FPI & DII activity on NSE, BSE & MSEI
        We compute the union bounding box of both tables (plus their section titles above)
        and clip exactly that region.
        """
        path = self.screenshot_path("fii_dii")
        print("[INFO] FII/DII (both tables)...")
        await self._goto_nse(page, NSE_FII_DII, wait_ms=6000)

        # Wait for both FII/DII tables to render
        try:
            await page.locator("#fiidiiTableNse, #fiidiiTable").first.wait_for(
                state="visible", timeout=10000)
        except Exception:
            pass
        await page.wait_for_timeout(1000)

        # Neutralize sticky/fixed headers so they don't overlay the clip region.
        await page.evaluate("""
            () => {
                for (const el of document.querySelectorAll('*')) {
                    const pos = getComputedStyle(el).position;
                    if (pos === 'fixed' || pos === 'sticky') el.style.position = 'static';
                }
            }
        """)
        await page.wait_for_timeout(300)

        # Compute the union region of both tables, INCLUDING each table's title heading above it.
        box = await page.evaluate("""
            () => {
                const ids = ['fiidiiTableNse', 'fiidiiTable'];
                let top = Infinity, bottom = -Infinity, left = Infinity, right = -Infinity, found = 0;
                for (const id of ids) {
                    const el = document.getElementById(id);
                    if (!el) continue;
                    found++;
                    const r = el.getBoundingClientRect();
                    const absTop = r.top + window.scrollY;
                    // include the heading just above the table (the "FII/FPI & DII…" title)
                    let headTop = absTop;
                    let prev = el.previousElementSibling || el.parentElement?.previousElementSibling;
                    if (prev) {
                        const pr = prev.getBoundingClientRect();
                        headTop = Math.min(headTop, pr.top + window.scrollY);
                    }
                    top = Math.min(top, headTop);
                    bottom = Math.max(bottom, absTop + r.height);
                    left = Math.min(left, r.left + window.scrollX);
                    right = Math.max(right, r.left + window.scrollX + r.width);
                }
                if (!found) return null;
                return { top, bottom, left, right, found };
            }
        """)

        if box and box.get("found", 0) >= 1:
            scroll_to = max(0, int(box["top"]) - 55)
            await page.evaluate(f"window.scrollTo(0, {scroll_to})")
            await page.wait_for_timeout(700)
            x = max(0, int(box["left"]) - 20)
            width = min(1920 - x, int(box["right"] - box["left"]) + 40)
            height = min(int(box["bottom"] - box["top"]) + 90, 1080)
            await self.clipped_screenshot(page, path, x=x, y=10, width=width, height=height)
            print(f"[OK] FII/DII (both tables, {box['found']}) -> {path}")
            return path

        # NO FALLBACK: the FII/DII tables weren't found — fail instead of saving a blind clip.
        print("[ERROR] FII/DII tables not found — FAILED (no fallback)")
        return None

    # ------------------------------------------------------------------ #
    #  6. PCR                                                              #
    # ------------------------------------------------------------------ #

    async def capture_pcr(self, page) -> str:
        """
        PCR OI + PCR Volume tables from IndiaInfoline (IIFL) — matches the reference PDF
        (Symbol / Put / Call / Ratio, Expiry-date dropdown, "Note: figures in Thousands").
        IIFL is not NSE, so navigate directly (no NSE bot-challenge wrapper).
        """
        path = self.screenshot_path("nifty_pcr")
        print("[INFO] PCR (IndiaInfoline)...")
        await page.goto(NSE_PCR, wait_until="domcontentloaded", timeout=PAGE_LOAD_TIMEOUT)
        await page.wait_for_timeout(5000)

        # Dismiss the push-notification prompt and any promo popups that overlay content.
        for sel in ['button:has-text("No Thanks")', 'text="No Thanks"',
                    'button:has-text("No, Thanks")', '[aria-label="Close"]',
                    'button:has-text("Close")', '.close', '#onesignal-popover-cancel-button']:
            try:
                b = page.locator(sel).first
                if await b.is_visible(timeout=1200):
                    await b.click(); await page.wait_for_timeout(400)
            except Exception:
                pass

        # Remove sticky/fixed overlays and known promo widgets so the clip is clean.
        await page.evaluate("""
            () => {
                for (const el of document.querySelectorAll('*')) {
                    const pos = getComputedStyle(el).position;
                    if (pos === 'fixed' || pos === 'sticky') el.style.display = 'none';
                }
            }
        """)
        await page.wait_for_timeout(300)

        # Compute the union of the "PCR OI" and "PCR Volume" headings + their tables,
        # constrained to the left content column (exclude the right "Invest wise" sidebar).
        box = await page.evaluate(r"""
            () => {
                const leaves = [...document.querySelectorAll('*')].filter(el => el.children.length === 0);
                const txt = el => (el.textContent || '').trim();
                const oi = leaves.find(el => /^PCR OI$/i.test(txt(el)));
                if (!oi) return null;
                // Bottom = the 2nd "Note: … in Thousands" (end of INDEX PCR Volume table).
                const notes = leaves.filter(el => /Figures are in Thousands/i.test(txt(el)));
                const oiTop = oi.getBoundingClientRect().top + window.scrollY;
                let bottom = oiTop + 760;
                if (notes.length >= 2) {
                    const r = notes[1].getBoundingClientRect();
                    // include the full 2nd note ("Volume Figures are in Thousands") + room below
                    bottom = r.top + window.scrollY + r.height + 36;
                }
                // Never run past the STOCKS section heading (small gap so we don't clip the note).
                const stocks = leaves.find(el => /^STOCKS$/i.test(txt(el)));
                if (stocks) {
                    const sTop = stocks.getBoundingClientRect().top + window.scrollY;
                    if (sTop > oiTop) bottom = Math.min(bottom, sTop - 6);
                }
                // Width from the data tables that fall within [oiTop, bottom].
                let left = Infinity, right = -Infinity;
                for (const t of document.querySelectorAll('table')) {
                    const r = t.getBoundingClientRect();
                    const aTop = r.top + window.scrollY;
                    if (aTop >= oiTop - 40 && aTop <= bottom && r.width > 200) {
                        left = Math.min(left, r.left + window.scrollX);
                        right = Math.max(right, r.left + window.scrollX + r.width);
                    }
                }
                if (!isFinite(left)) { left = 300; right = 900; }
                return { top: oiTop, bottom, left, right, count: 2 };
            }
        """)

        if box and box.get("count", 0) >= 1:
            # Headroom above PCR OI to include the Expiry Date selector.
            scroll_to = max(0, int(box["top"]) - 90)
            await page.evaluate(f"window.scrollTo(0, {scroll_to})")
            await page.wait_for_timeout(700)
            # Less left-cropping (more margin on the left so the Symbol column isn't clipped)
            # and extra bottom room so the final PCR Volume line/note isn't cut.
            x = max(0, int(box["left"]) - 45)
            width = min(1920 - x, int(box["right"] - box["left"]) + 70)
            height = min(int(box["bottom"] - box["top"]) + 150, 1080)
            await self.clipped_screenshot(page, path, x=x, y=10, width=width, height=height)
            print(f"[OK] PCR (IIFL OI+Volume tables, {box['count']}) -> {path}")
            return path

        # NO FALLBACK: PCR OI/Volume tables not found — fail instead of a blind clip.
        print("[ERROR] PCR tables not found — FAILED (no fallback)")
        return None

    # ------------------------------------------------------------------ #
    #  Main entry point                                                    #
    # ------------------------------------------------------------------ #

    async def _run_capture(self, key: str, fn, page) -> str | None:
        """Run a single capture function, catching all errors gracefully."""
        try:
            return await fn(page)
        except NSEBlockedError as e:
            print(f"[ERROR] {key} skipped — bot challenge: {e!s:.100}")
            return None
        except Exception as e:
            print(f"[ERROR] {key} failed: {e!s:.120}")
            return None

    async def capture(self) -> dict:
        """
        Every NSE capture gets its OWN isolated browser context with a homepage warmup.
        NSE throws ERR_HTTP2_PROTOCOL_ERROR when reusing a connection across navigations,
        so a fresh context (new cookies/connection) per page is the reliable approach.
        """
        results = {}
        captures = [
            ("nse_market_breadth", self.capture_market_breadth),
            ("nifty_option_chain", lambda p: self.capture_option_chain(p, "monthly",  "nifty_option_chain")),
            ("nifty_option_leaps", lambda p: self.capture_option_chain(p, "Dec 2026", "nifty_option_leaps")),
            ("nifty_futures",      self.capture_nifty_futures),
            ("fii_dii",            self.capture_fii_dii),
            ("nifty_pcr",          self.capture_pcr),
        ]

        for key, fn in captures:
            # Responsive cancel: if the user pressed Stop, don't start any more NSE captures.
            if self.cancel_check():
                print(f"[INFO] Cancelled — skipping remaining NSE capture: {key}")
                results[key] = None
                continue
            ctx, page = await self.new_isolated_page()
            try:
                print(f"[INFO] NSE warmup for {key} (isolated context)...")
                await page.goto(NSE_HOME, wait_until="domcontentloaded", timeout=PAGE_LOAD_TIMEOUT)
                await page.wait_for_timeout(4000)
                await self._dismiss_banners(page)
                results[key] = await self._run_capture(key, fn, page)
            finally:
                await ctx.close()
            await asyncio.sleep(4)  # brief pause between contexts
        return results

    async def _wait_between_groups(self):
        """Brief pause between browser groups to let NSE rate-limit window reset."""
        print("[INFO] Pausing 8s between capture groups...")
        await asyncio.sleep(8)


async def _test():
    async with NSEScreenshotter() as s:
        results = await s.capture()
    print("\nResults:")
    for k, v in results.items():
        status = "OK" if v else "FAILED/BLOCKED"
        line = f"  [{status}] {k}: {v}"
        print(line.encode("ascii", errors="replace").decode("ascii"))

if __name__ == "__main__":
    asyncio.run(_test())
