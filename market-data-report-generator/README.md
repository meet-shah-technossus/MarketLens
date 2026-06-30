# Market Data Report Generator — Technossus

Captures 19 real-time market screenshots, crops them clean, and assembles a polished,
branded **Word + PDF** report (cover page → contents page → the report) — driven from a
modern web UI.

> Runs **locally**. Two parts: a Python **backend** (Playwright capture + Word/PDF
> generation) and a React **frontend** (the UI). Run each in its own terminal.

---

## Folder structure

```
market-data-report-generator/
├── backend/        # Python: Flask API + Playwright capture + Word/PDF generation
│   ├── app.py              # Flask JSON API (also serves the built frontend)
│   ├── config/             # settings, branding, screenshot catalog
│   ├── screenshotter/      # one module per source (NSE, investing.com, Google Finance, …)
│   ├── processor/          # image crop / standardize
│   ├── generator/          # docx_builder + pdf_builder (cover, contents, report)
│   ├── orchestrator/       # pipeline.py — selection → capture → process → docx → pdf
│   ├── output/             # generated Market_Data_<date>.docx / .pdf
│   └── requirements.txt
└── frontend/       # React 18 + Vite + TypeScript + Tailwind + Framer Motion
```

---

## One-time setup

**Backend** (Python 3.12). A virtual environment named `.venv` already exists at the project
root and has every dependency installed. If you ever need to recreate it:

```bash
cd "C:\Users\Dell\Scraper_with_Screenshot_capturing_&_Document_creation"
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r market-data-report-generator\backend\requirements.txt
.venv\Scripts\python.exe -m playwright install chromium
```

**Frontend** (Node 18+). Install + build once:

```bash
cd "C:\Users\Dell\Scraper_with_Screenshot_capturing_&_Document_creation\market-data-report-generator\frontend"
npm install
npm run build
```

---

## Running the app (two VS Code terminals)

Open **two** integrated terminals in VS Code, from the workspace root
(`C:\Users\Dell\Scraper_with_Screenshot_capturing_&_Document_creation`).

### Terminal 1 — Backend (Flask API on :5000)

```powershell
cd "C:\Users\Dell\Scraper_with_Screenshot_capturing_&_Document_creation\market-data-report-generator\backend"
..\..\.venv\Scripts\python.exe app.py
```

### Terminal 2 — Frontend (Vite dev server on :5173, proxies /api to :5000)

```powershell
cd "C:\Users\Dell\Scraper_with_Screenshot_capturing_&_Document_creation\market-data-report-generator\frontend"
npm run dev
```

Then open **http://localhost:5173**.

> **Single-command alternative:** after `npm run build`, the backend serves the built UI
> directly — just run Terminal 1 and open **http://127.0.0.1:5000** (no frontend terminal needed).

---

## Using it

1. Pick the data points you want (or "Select all").
2. Choose format (Word / PDF) and market status.
3. Click **Generate Report** (disabled after the first click — no double runs).
4. Watch live per-screenshot progress. Refreshing the page **resumes** the same run.
5. Download the **Word**, the **PDF**, or **both at once**.

A capture that can't be obtained accurately is marked **FAILED** and appears as a labelled
placeholder in the report — the tool never substitutes stale/fallback data.

---

## Notes & known limitations

- **No fallback data, ever.** Every capture confirms the live target loaded before saving;
  otherwise it reports FAILED. The report shows a placeholder for failed items.
- **`Nifty Long Options (Dec 2026)`** currently fails on NSE: NSE's option-chain page does not
  re-render the table for long-dated expiries via its dropdown (the data isn't in the page
  payload), so it is reported FAILED rather than showing the wrong expiry.
- **DXY** uses investing.com (MarketWatch blocks automation); **Gold & Silver** uses
  goodreturns.in (goldprice.org returns HTTP 403); **PCR** uses IndiaInfoline. These were
  chosen because the originally-listed sources block automated access.
- **Fresh every run:** each capture navigates to the live page and overwrites its PNG in
  `backend/screenshots/`. After the Word + PDF are built, those screenshots **and** the
  `processed/` images are **automatically deleted** (they're already embedded in the report) —
  so nothing stale is ever reused and disk/memory stays clean.
- **Low memory:** `DEVICE_SCALE_FACTOR=1` (1920×1080 images) + the test Chromium launches with
  memory-reduction flags (capped V8 heap, single renderer, no per-iframe processes). If you still
  hit `MemoryError`, **close some of your own Chrome tabs / heavy apps** during a run — the tool
  competes with them for RAM. Microsoft Word is required for PDF export (`docx2pdf`); the PDF step
  has a timeout so a Word hang never blocks the report.
- The project path contains `&`, which breaks npm's `.bin` shim — the `npm run` scripts call
  `node node_modules/vite/bin/vite.js` directly to work around it.

---

© 2026 Technossus. All rights reserved.
