"""
Job runner — runs ONE report-generation pipeline in its own OS process.

Launched by the Flask server as a subprocess so all the heavy memory (Playwright browser,
Pillow, python-docx, Word/COM) lives in a short-lived process that fully releases its RAM on
exit. The Flask server stays tiny and just reads the JSON status file this writes — which is
why the server no longer hits MemoryError and the UI always reaches the download page.

Usage (invoked by app.py, not by hand):
    python -m orchestrator.run_job <status_file.json> <payload.json>

`payload.json` = {"selected": [...], "formats": [...], "market_status": "Closed"}
The status file is updated atomically with: state, percent, message, items, docx, pdf, error.
"""
import asyncio
import json
import os
import sys
import tempfile
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from orchestrator.pipeline import Pipeline


def _atomic_write(path: str, data: dict):
    """Write JSON atomically (temp file + replace) so the reader never sees a partial file."""
    d = os.path.dirname(path) or "."
    os.makedirs(d, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=d, suffix=".tmp")
    try:
        with os.fdopen(fd, "w") as f:
            json.dump(data, f)
        os.replace(tmp, path)
    except Exception:
        try:
            os.remove(tmp)
        except Exception:
            pass


def main():
    if len(sys.argv) < 3:
        print("usage: run_job.py <status_file> <payload_json>")
        sys.exit(2)
    status_file = sys.argv[1]
    payload = json.loads(sys.argv[2])

    selected = payload.get("selected", [])
    formats = payload.get("formats", ["docx", "pdf"])
    market_status = payload.get("market_status", "Closed")

    # Windows + Playwright need the Proactor loop for subprocesses.
    if sys.platform == "win32":
        try:
            asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())
        except Exception:
            pass

    # Shared mutable status, flushed to disk on every update.
    state = {
        "id": os.path.splitext(os.path.basename(status_file))[0],
        "state": "running",
        "percent": 0.0,
        "message": "Starting…",
        "items": {sid: "pending" for sid in selected},
        "has_docx": False,
        "has_pdf": False,
        "docx": None,
        "pdf": None,
        "error": None,
        "started": datetime.now().isoformat(),
    }

    def flush():
        _atomic_write(status_file, state)

    def progress_cb(percent, message):
        state["percent"] = round(float(percent), 1)
        state["message"] = str(message)
        flush()

    def item_cb(sid, status):
        if sid in state["items"]:
            state["items"][sid] = status
            flush()

    flush()  # initial

    # Graceful cancel: the Flask server drops a "<status_file_dir>/<id>.cancel" file; the
    # pipeline polls this between captures and, if set, stops capturing and finalizes the
    # report with whatever has been captured so far.
    cancel_flag = os.path.splitext(status_file)[0] + ".cancel"

    def cancel_check():
        return os.path.exists(cancel_flag)

    pipe = Pipeline(progress_cb=progress_cb, item_cb=item_cb, cancel_check=cancel_check)

    async def _go():
        return await pipe.run(selected_ids=selected, formats=formats, market_status=market_status)

    try:
        result = asyncio.run(_go())
        state["docx"] = result.get("docx")
        state["pdf"] = result.get("pdf")
        state["has_docx"] = bool(result.get("docx"))
        state["has_pdf"] = bool(result.get("pdf"))
        state["state"] = "done"
        state["percent"] = 100.0
        state["message"] = "Report ready"
    except Exception as e:
        state["state"] = "error"
        state["error"] = f"{e!s:.300}"
        state["message"] = "Generation failed"
    finally:
        flush()


if __name__ == "__main__":
    main()
