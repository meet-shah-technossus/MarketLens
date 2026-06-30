"""
Phase 8 — Backend JSON API (Flask).

This is an API-only backend: the Playwright capture, image processing, and Word/PDF
generation are all Python, so a Python server is required. The user-facing UI is a modern
React + Vite + Tailwind + Framer Motion single-page app (see ./frontend). After the frontend
is built (`npm run build`), this server also serves the static build from frontend/dist, so
the whole app runs with a single command: `python app.py`.

Endpoints:
  GET  /                       -> serves the built React app (frontend/dist/index.html)
  GET  /api/catalog            -> grouped screenshot catalog
  POST /api/generate           -> start a generation job (background thread) -> {task_id}
  GET  /api/status/<task_id>   -> live progress (overall % + per-screenshot state)
  GET  /api/download/<id>/<fmt>-> download the finished docx/pdf

Dev mode: run the Vite dev server (`npm run dev`) which proxies /api to this server.

Run:  python app.py   ->  http://127.0.0.1:5000
"""
import json
import os
import subprocess
import sys
import threading
import uuid

from flask import Flask, request, jsonify, send_file, abort, send_from_directory

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from config.settings import OUTPUT_DIR, FLASK_HOST, FLASK_PORT

BASE_DIR = os.path.dirname(os.path.abspath(__file__))            # .../backend
PROJECT_ROOT = os.path.dirname(BASE_DIR)                          # project root
FRONTEND_DIST = os.path.join(PROJECT_ROOT, "frontend", "dist")   # frontend/ is a sibling of backend/

app = Flask(__name__, static_folder=None)

# ----------------------------------------------------------------------------- #
#  Screenshot catalog (grouped for the UI)                                       #
# ----------------------------------------------------------------------------- #

CATALOG = [
    {
        "group": "Charts",
        "icon": "candlestick",
        "blurb": "Live TradingView candlestick charts",
        "items": [
            {"id": "nifty_daily",     "label": "Nifty Daily Chart",        "source": "investing.com"},
            {"id": "nifty_15min",     "label": "Nifty 15 Min Chart",       "source": "investing.com"},
            {"id": "nifty_5min",      "label": "Nifty 5 Min Chart",        "source": "investing.com"},
            {"id": "banknifty_daily", "label": "Bank Nifty Daily Chart",   "source": "investing.com"},
            {"id": "banknifty_15min", "label": "Bank Nifty 15 Min Chart",  "source": "investing.com"},
        ],
    },
    {
        "group": "NSE Data",
        "icon": "chart",
        "blurb": "Option chains, futures, breadth & flows",
        "items": [
            {"id": "nse_market_breadth", "label": "NSE Market Breadth",            "source": "nseindia.com"},
            {"id": "nifty_option_chain", "label": "Nifty Monthly Option Chain",    "source": "nseindia.com"},
            {"id": "nifty_option_leaps", "label": "Nifty Long Options (Dec 2026)", "source": "nseindia.com"},
            {"id": "nifty_futures",      "label": "Nifty Future Data",             "source": "nseindia.com"},
            {"id": "fii_dii",            "label": "FII / DII Data",                "source": "nseindia.com"},
            {"id": "nifty_pcr",          "label": "Nifty PCR (Put-Call Ratio)",    "source": "niftytrader.in"},
        ],
    },
    {
        "group": "Global Markets",
        "icon": "globe",
        "blurb": "Indices, crypto, currencies, commodities & bonds",
        "items": [
            {"id": "india_vix",        "label": "India VIX & US Markets",  "source": "Google Finance"},
            {"id": "bitcoin",          "label": "Bitcoin",                 "source": "Google Finance"},
            {"id": "usd_inr",          "label": "USD / INR",               "source": "Google Finance"},
            {"id": "dxy",              "label": "US Dollar Index (DXY)",   "source": "investing.com"},
            {"id": "brent_oil",        "label": "Brent Oil",               "source": "Google Finance"},
            {"id": "gold_silver",      "label": "Gold & Silver",           "source": "goodreturns.in"},
            {"id": "us_bond_yield",    "label": "US Bond Yield (10Y)",     "source": "CNBC"},
            {"id": "india_bond_yield", "label": "India Bond Yield (10Y)",  "source": "investing.com"},
        ],
    },
]

ALL_IDS = [it["id"] for g in CATALOG for it in g["items"]]

# ----------------------------------------------------------------------------- #
#  Jobs — each generation runs in its OWN subprocess (orchestrator/run_job.py).   #
#  All heavy memory (browser, Pillow, Word) lives in that short-lived process, so #
#  this Flask server stays tiny and never hits MemoryError. Status is exchanged   #
#  via a small JSON file per job under backend/jobs/.                             #
# ----------------------------------------------------------------------------- #

JOBS_DIR = os.path.join(BASE_DIR, "jobs")
os.makedirs(JOBS_DIR, exist_ok=True)

# Track each job's subprocess so we can detect an unexpected death (e.g. OOM-killed) and
# surface it as an error instead of leaving the UI polling a "running" status forever.
JOB_PROCS = {}


def _clear_jobs_on_startup():
    """
    Wipe all job status/cancel files on server startup.

    Rationale: killing the backend kills every capture subprocess (they're our children), so
    any 'progress' from a previous run is dead. By clearing the job files, a UI that had a
    task id saved in localStorage will get a 404 on its next poll and reset itself to the home
    page — exactly the desired behaviour ("killing the session deletes progress → go home").

    A backend that keeps running never calls this again, so a plain browser refresh still
    resumes the in-flight task (its job file is untouched).
    """
    removed = 0
    try:
        for fn in os.listdir(JOBS_DIR):
            if fn.endswith(".json") or fn.endswith(".cancel"):
                try:
                    os.remove(os.path.join(JOBS_DIR, fn))
                    removed += 1
                except Exception:
                    pass
    except Exception:
        pass
    if removed:
        print(f"[STARTUP] Cleared {removed} stale job file(s) from a previous session.")


def _status_path(task_id: str) -> str:
    return os.path.join(JOBS_DIR, f"{task_id}.json")


def _write_status(task_id: str, data: dict):
    try:
        with open(_status_path(task_id), "w") as f:
            json.dump(data, f)
    except Exception:
        pass


def _read_status(task_id: str):
    path = _status_path(task_id)
    if not os.path.exists(path):
        return None
    try:
        with open(path, "r") as f:
            return json.load(f)
    except Exception:
        # A concurrent atomic-rename can momentarily race; treat as "still running".
        return {"id": task_id, "state": "running", "percent": 0.0,
                "message": "Working…", "items": {}, "has_docx": False,
                "has_pdf": False, "error": None}


# ----------------------------------------------------------------------------- #
#  API routes                                                                    #
# ----------------------------------------------------------------------------- #

@app.route("/api/catalog")
def api_catalog():
    return jsonify(CATALOG)


@app.route("/api/generate", methods=["POST"])
def api_generate():
    data = request.get_json(force=True) or {}
    selected = [s for s in data.get("selected", []) if s in ALL_IDS]
    formats = [f for f in data.get("formats", ["docx", "pdf"]) if f in ("docx", "pdf")]
    market_status = data.get("market_status", "Closed")

    if not selected:
        return jsonify({"error": "No screenshots selected"}), 400
    if not formats:
        formats = ["docx"]

    task_id = uuid.uuid4().hex[:12]
    status_file = _status_path(task_id)
    # Seed an initial status file so the first poll succeeds immediately.
    with open(status_file, "w") as f:
        json.dump({"id": task_id, "state": "running", "percent": 0.0,
                   "message": "Queued…", "items": {s: "pending" for s in selected},
                   "has_docx": False, "has_pdf": False, "error": None}, f)

    payload = json.dumps({"selected": selected, "formats": formats,
                          "market_status": market_status})
    # Spawn the pipeline in a separate process (sys.executable = this .venv's python).
    # Pipe its stdout back so the live capture logs ([OK] …) show in THIS server terminal.
    proc = subprocess.Popen(
        [sys.executable, "-u", "-m", "orchestrator.run_job", status_file, payload],
        cwd=BASE_DIR,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1,
    )
    JOB_PROCS[task_id] = proc

    def _forward_logs(p, tid):
        try:
            for line in iter(p.stdout.readline, ""):
                if line:
                    print(f"[job {tid}] {line.rstrip()}", flush=True)
        except Exception:
            pass

    threading.Thread(target=_forward_logs, args=(proc, task_id), daemon=True).start()
    return jsonify({"task_id": task_id})


@app.route("/api/cancel/<task_id>", methods=["POST"])
def api_cancel(task_id):
    """
    Request cancellation: the worker stops capturing further items and finalizes the report
    with whatever has been captured so far (the rest become placeholders). We do this with a
    cancel-flag file the pipeline polls between captures — a graceful stop, not a kill.
    """
    if _read_status(task_id) is None:
        return jsonify({"error": "Unknown task"}), 404
    try:
        open(os.path.join(JOBS_DIR, f"{task_id}.cancel"), "w").close()
    except Exception:
        pass
    return jsonify({"ok": True})


@app.route("/api/status/<task_id>")
def api_status(task_id):
    st = _read_status(task_id)
    if st is None:
        return jsonify({"error": "Unknown task"}), 404

    # If the status still says "running" but the worker process has exited (e.g. it was
    # OOM-killed), surface an error so the UI stops waiting forever.
    if st.get("state") == "running":
        proc = JOB_PROCS.get(task_id)
        if proc is not None and proc.poll() is not None:
            st["state"] = "error"
            st["message"] = "Generation stopped unexpectedly (the worker process exited — " \
                            "likely low memory). Close some apps/tabs and try again."
            st["error"] = f"worker exited with code {proc.returncode}"
            _write_status(task_id, st)

    return jsonify({
        "id": st.get("id", task_id),
        "state": st.get("state", "running"),
        "percent": st.get("percent", 0.0),
        "message": st.get("message", ""),
        "items": st.get("items", {}),
        "has_docx": st.get("has_docx", False),
        "has_pdf": st.get("has_pdf", False),
        "error": st.get("error"),
    })


@app.route("/api/download/<task_id>/<fmt>")
def api_download(task_id, fmt):
    st = _read_status(task_id)
    if not st:
        abort(404)
    path = st.get(fmt)
    if not path or not os.path.exists(path):
        abort(404)
    return send_file(path, as_attachment=True, download_name=os.path.basename(path))


# ----------------------------------------------------------------------------- #
#  Serve the built React app (production) — single-command run                   #
# ----------------------------------------------------------------------------- #

@app.route("/", defaults={"path": ""})
@app.route("/<path:path>")
def serve_frontend(path):
    if not os.path.isdir(FRONTEND_DIST):
        return (
            "<h1>Frontend not built</h1>"
            "<p>Run <code>cd frontend &amp;&amp; npm install &amp;&amp; npm run build</code>, "
            "then restart this server. For development run <code>npm run dev</code> "
            "(Vite proxies /api here).</p>",
            200,
        )
    full = os.path.join(FRONTEND_DIST, path)
    if path and os.path.exists(full) and os.path.isfile(full):
        return send_from_directory(FRONTEND_DIST, path)
    return send_from_directory(FRONTEND_DIST, "index.html")  # SPA fallback


if __name__ == "__main__":
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    # Fresh start: discard any in-flight jobs from a previous (now-killed) backend session so
    # the UI resets to the home page instead of resuming a dead progress screen.
    _clear_jobs_on_startup()
    print(f"\n  MarketLens — Market Data Reports — http://{FLASK_HOST}:{FLASK_PORT}\n")
    # Serve with waitress (a lean production WSGI server) instead of the werkzeug dev server,
    # which was memory-heavy per request. Each generation runs in its own subprocess, so this
    # server process stays small.
    try:
        from waitress import serve
        serve(app, host=FLASK_HOST, port=FLASK_PORT, threads=8)
    except ImportError:
        print("[INFO] waitress not installed — falling back to Flask dev server.")
        app.run(host=FLASK_HOST, port=FLASK_PORT, threaded=True)
