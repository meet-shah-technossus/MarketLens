"""
Phase 7 — Orchestrator / Pipeline Manager.

Coordinates the full end-to-end flow:
    selection → capture → process → generate (docx + optional pdf) → return paths

Design:
  - Screenshots are grouped by their capture MODULE so each module's browser session is
    reused efficiently (and module-specific anti-bot handling applies).
  - Capture order is chosen to be polite to rate-limited sources.
  - Every screenshot is independent: one failure never aborts the run — it's recorded and
    the pipeline continues, inserting a placeholder in the document.
  - Progress is reported via an optional callback(percent, message) so a UI (Phase 8) can
    show a live progress bar. A console default is provided.

Public entry point: `Pipeline.run(selected_ids, formats, progress_cb)`.
"""
import asyncio
import json
import os
from datetime import datetime

from config.settings import SCREENSHOTS_DIR, OUTPUT_DIR
from processor.crop import ImageProcessor
from generator.docx_builder import DocxBuilder
from generator.pdf_builder import docx_to_pdf


# All 19 screenshot IDs grouped by capture module, in polite capture order.
# Each entry: (module_key, [shot_ids handled by that module])
MODULE_ORDER = [
    "google_finance",   # fast, batch (india_vix, bitcoin, usd_inr, brent_oil)
    "investing_bond",   # india_bond_yield
    "marketwatch",      # dxy (investing.com)
    "cnbc",             # us_bond_yield
    "goldprice",        # gold_silver (goodreturns.in)
    "investing_chart",  # 5 charts (isolated contexts; Cloudflare-sensitive)
    "nse",              # 6 NSE captures (isolated contexts; rate-limited)
]

# Which shot_ids each module produces (must match screenshot_path names used in code)
MODULE_SHOTS = {
    "google_finance":  ["india_vix", "bitcoin", "usd_inr", "brent_oil"],
    "investing_bond":  ["india_bond_yield"],
    "marketwatch":     ["dxy"],
    "cnbc":            ["us_bond_yield"],
    "goldprice":       ["gold_silver"],
    "investing_chart": ["nifty_daily", "nifty_15min", "nifty_5min",
                        "banknifty_daily", "banknifty_15min"],
    "nse":             ["nse_market_breadth", "nifty_option_chain", "nifty_option_leaps",
                        "nifty_futures", "fii_dii", "nifty_pcr"],
}

ALL_SHOT_IDS = [sid for m in MODULE_ORDER for sid in MODULE_SHOTS[m]]


def _default_progress(percent: float, message: str):
    print(f"[{percent:5.1f}%] {message}", flush=True)


class Pipeline:
    """End-to-end report generation pipeline."""

    def __init__(self, progress_cb=None, item_cb=None, cancel_check=None):
        self.progress = progress_cb or _default_progress
        # item_cb(shot_id, status) — status in {"capturing","done","failed","skipped"}; UI hook
        self.item_cb = item_cb or (lambda shot_id, status: None)
        # cancel_check() -> bool: when True, stop capturing further modules and finalize
        # the report with whatever has been captured so far.
        self.cancel_check = cancel_check or (lambda: False)
        self.processor = ImageProcessor()

    # ------------------------------------------------------------------ #
    #  Capture                                                            #
    # ------------------------------------------------------------------ #

    async def _capture_module(self, module_key: str, wanted: set) -> dict:
        """Run one module's screenshotter and return {shot_id: path|None} for wanted ids."""
        results = {}
        try:
            if module_key == "google_finance":
                from screenshotter.google_finance import GoogleFinanceScreenshotter
                async with GoogleFinanceScreenshotter() as s:
                    s.cancel_check = self.cancel_check
                    # capture() does all 4; we keep only the wanted ones
                    full = await s.capture()
                    results = {k: v for k, v in full.items() if k in wanted}
            elif module_key == "investing_bond":
                from screenshotter.investing_bond import InvestingBondScreenshotter
                async with InvestingBondScreenshotter() as s:
                    results = await s.capture()
            elif module_key == "marketwatch":
                from screenshotter.marketwatch import MarketWatchScreenshotter
                async with MarketWatchScreenshotter() as s:
                    results = await s.capture()
            elif module_key == "cnbc":
                from screenshotter.cnbc import CNBCScreenshotter
                async with CNBCScreenshotter() as s:
                    results = await s.capture()
            elif module_key == "goldprice":
                from screenshotter.goldprice import GoldPriceScreenshotter
                async with GoldPriceScreenshotter() as s:
                    results = await s.capture()
            elif module_key == "investing_chart":
                from screenshotter.investing_chart import InvestingChartScreenshotter
                async with InvestingChartScreenshotter() as s:
                    s.cancel_check = self.cancel_check
                    full = await s.capture()
                    results = {k: v for k, v in full.items() if k in wanted}
            elif module_key == "nse":
                from screenshotter.nse import NSEScreenshotter
                async with NSEScreenshotter() as s:
                    s.cancel_check = self.cancel_check
                    full = await s.capture()
                    results = {k: v for k, v in full.items() if k in wanted}
        except Exception as e:
            print(f"[ERROR] Module {module_key} crashed: {e!s:.120}", flush=True)
            for sid in wanted:
                results.setdefault(sid, None)
        # Ensure every wanted id has an entry
        for sid in wanted:
            results.setdefault(sid, None)
        return {k: results[k] for k in wanted}

    async def capture_all(self, selected_ids: list) -> dict:
        """Capture all selected screenshots, grouped by module. Returns {shot_id: path|None}."""
        selected = set(selected_ids)
        captured = {}

        # Determine which modules are needed
        active_modules = [(m, set(MODULE_SHOTS[m]) & selected)
                          for m in MODULE_ORDER]
        active_modules = [(m, w) for m, w in active_modules if w]

        # Advance the % bar by ITEMS COMPLETED (not modules) so it moves smoothly even during
        # the long NSE module — captures span 5% .. 75%.
        total_items = sum(len(w) for _, w in active_modules) or 1
        done_items = 0
        for module_key, wanted in active_modules:
            # Graceful cancel: stop capturing further modules, finalize with what we have.
            if self.cancel_check():
                self.progress(5 + (done_items / total_items) * 70,
                              "Cancelled — finalizing with captured items…")
                for sid in wanted:
                    captured.setdefault(sid, None)
                    self.item_cb(sid, "skipped")
                continue
            pct = 5 + (done_items / total_items) * 70
            self.progress(pct, f"Capturing {module_key} ({len(wanted)} item(s))…")
            for sid in wanted:
                self.item_cb(sid, "capturing")
            res = await self._capture_module(module_key, wanted)
            captured.update(res)
            # If a Stop was requested, items this module couldn't capture were skipped, not
            # failed — reflect that distinction in the per-item status the UI shows.
            cancelled = self.cancel_check()
            for sid in wanted:
                if res.get(sid):
                    self.item_cb(sid, "done")
                else:
                    self.item_cb(sid, "skipped" if cancelled else "failed")
            done_items += len(wanted)
            ok = sum(1 for v in res.values() if v)
            self.progress(5 + (done_items / total_items) * 70,
                          f"{module_key}: {ok}/{len(wanted)} captured")
            # The module's browser has closed (async with); reclaim Python memory and give
            # the OS a moment to release the browser subprocess before the next module.
            import gc; gc.collect()
            await asyncio.sleep(1)

        return captured

    # ------------------------------------------------------------------ #
    #  Full run                                                           #
    # ------------------------------------------------------------------ #

    async def run(self, selected_ids: list = None, formats: list = None,
                  market_status: str = "Closed", report_dt: datetime = None) -> dict:
        """
        Run the full pipeline.
          selected_ids: list of shot ids to include (default = all 19)
          formats: subset of ["docx", "pdf"] (default both)
        Returns a result dict with paths and a per-screenshot status map.
        """
        selected_ids = selected_ids or list(ALL_SHOT_IDS)
        formats = formats or ["docx", "pdf"]
        report_dt = report_dt or datetime.now()

        self.progress(0, "Starting report generation...")

        # 1. Capture
        captured = await self.capture_all(selected_ids)

        # 2. Process images
        self.progress(78, "Processing images (crop / standardize)...")
        processed = self.processor.process_all(captured)

        # 3. Build the image map for the document (only selected ids, in layout order)
        image_map = {sid: processed.get(sid) for sid in selected_ids}

        # 4. Generate Word — DYNAMIC: only the user-selected sections appear (Contents + body),
        #    with no placeholders for unselected items.
        out = {"docx": None, "pdf": None, "status": {}}
        self.progress(85, "Building Word document...")
        builder = DocxBuilder()
        docx_path = builder.build(image_map, selected_ids=selected_ids,
                                  report_dt=report_dt, market_status=market_status)
        out["docx"] = docx_path

        # 5. PDF
        if "pdf" in formats:
            self.progress(93, "Converting to PDF...")
            out["pdf"] = docx_to_pdf(docx_path)

        # 6. Status summary
        out["status"] = {sid: bool(captured.get(sid)) for sid in selected_ids}
        ok = sum(1 for v in out["status"].values() if v)

        # 7. Clean up the captured + processed images now that they're embedded in the
        #    report — frees disk/memory; the next run captures everything fresh.
        self._cleanup_images()

        self.progress(100, f"Done — {ok}/{len(selected_ids)} captured. "
                           f"docx={'yes' if out['docx'] else 'no'}, "
                           f"pdf={'yes' if out['pdf'] else 'no'}")

        # Persist a run summary
        summary_path = os.path.join(OUTPUT_DIR, "last_run.json")
        with open(summary_path, "w") as f:
            json.dump({
                "timestamp": report_dt.isoformat(),
                "selected": selected_ids,
                "status": out["status"],
                "docx": out["docx"], "pdf": out["pdf"],
            }, f, indent=2)
        return out

    @staticmethod
    def _cleanup_images():
        """Delete captured screenshots and processed images after the report is built."""
        from processor.crop import PROCESSED_DIR
        removed = 0
        for folder in (SCREENSHOTS_DIR, PROCESSED_DIR):
            if not os.path.isdir(folder):
                continue
            for fn in os.listdir(folder):
                if fn.lower().endswith(".png"):
                    try:
                        os.remove(os.path.join(folder, fn))
                        removed += 1
                    except Exception:
                        pass
        print(f"[CLEANUP] Removed {removed} intermediate image(s) (screenshots + processed).")


async def _test():
    """Run the full pipeline for all screenshots."""
    pipe = Pipeline()
    result = await pipe.run()
    print("\n=== PIPELINE RESULT ===")
    print("docx:", result["docx"])
    print("pdf :", result["pdf"])
    ok = sum(1 for v in result["status"].values() if v)
    print(f"captured: {ok}/{len(result['status'])}")
    for sid, good in result["status"].items():
        if not good:
            print(f"  MISSING: {sid}")


if __name__ == "__main__":
    import sys
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    asyncio.run(_test())
