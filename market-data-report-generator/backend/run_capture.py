"""
Top-level capture runner — avoids the -m module sys.modules conflict.
Writes results to capture_status.json so the outcome survives even if the
terminal output is buffered/lost.
Usage:
    python run_capture.py goldprice
    python run_capture.py nse
    python run_capture.py chart
    python run_capture.py all
"""
import asyncio
import json
import os
import sys

STATUS_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "capture_status.json")


def _write_status(target: str, results: dict):
    """Write capture results to a JSON file (size of each output image included)."""
    out = {}
    for k, v in results.items():
        entry = {"path": v, "ok": bool(v)}
        if v and os.path.exists(v):
            entry["bytes"] = os.path.getsize(v)
        out[k] = entry
    payload = {"target": target, "results": out}
    with open(STATUS_FILE, "w") as f:
        json.dump(payload, f, indent=2)
    # Also print (may or may not survive buffering)
    print(f"\n=== {target} results ===")
    for k, e in out.items():
        b = e.get("bytes", 0)
        print(f"  [{'OK' if e['ok'] else 'FAIL'}] {k}: {b} bytes")


async def run_goldprice():
    from screenshotter.goldprice import GoldPriceScreenshotter
    async with GoldPriceScreenshotter() as s:
        r = await s.capture()
    _write_status("goldprice", r)

async def run_nse():
    from screenshotter.nse import NSEScreenshotter
    async with NSEScreenshotter() as s:
        r = await s.capture()
    _write_status("nse", r)

async def run_chart():
    from screenshotter.investing_chart import InvestingChartScreenshotter
    async with InvestingChartScreenshotter() as s:
        r = await s.capture()
    _write_status("chart", r)

async def run_all():
    from screenshotter.investing_chart import InvestingChartScreenshotter
    from screenshotter.nse import NSEScreenshotter
    from screenshotter.goldprice import GoldPriceScreenshotter
    combined = {}
    async with GoldPriceScreenshotter() as s:
        combined.update(await s.capture())
    async with InvestingChartScreenshotter() as s:
        combined.update(await s.capture())
    async with NSEScreenshotter() as s:
        combined.update(await s.capture())
    _write_status("all", combined)

targets = {
    "goldprice": run_goldprice,
    "nse":       run_nse,
    "chart":     run_chart,
    "all":       run_all,
}

target = sys.argv[1] if len(sys.argv) > 1 else "all"
if target not in targets:
    print(f"Unknown target '{target}'. Choose from: {list(targets)}")
    sys.exit(1)

asyncio.run(targets[target]())
