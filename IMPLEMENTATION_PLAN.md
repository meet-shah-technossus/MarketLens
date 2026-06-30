# Market Data Report Generator — Implementation Plan

> **Project Goal:** Build a Python-based tool that uses Playwright to capture real-time screenshots from financial websites, crops them to show only relevant data, and generates a professional Word/PDF document with Technossus branding — all triggered on-demand by the user through a UI.

---

## Table of Contents

1. [Project Overview](#1-project-overview)
2. [Document Structure (Reference PDF)](#2-document-structure-reference-pdf)
3. [Screenshot Catalog — Sources, URLs, and Capture Strategy](#3-screenshot-catalog--sources-urls-and-capture-strategy)
4. [Technical Challenges & Solutions](#4-technical-challenges--solutions)
5. [Technossus Branding Specification](#5-technossus-branding-specification)
6. [Phase-by-Phase Implementation Plan](#6-phase-by-phase-implementation-plan)
7. [Technology Stack](#7-technology-stack)
8. [UI Design — User Flow](#8-ui-design--user-flow)
9. [File & Folder Structure](#9-file--folder-structure)

---

## 1. Project Overview

### What We're Building

A web application where a user can:
1. Select which market data screenshots they want (checkboxes or "Select All")
2. Click a button to trigger the automation
3. The system crawls each website using Playwright, captures screenshots, crops them to show only relevant data
4. A Word document (.docx) and/or PDF is generated with all screenshots, Technossus branding (header, footer, color scheme), and proper formatting
5. User downloads the final document

### Core Pipeline

```
User Selection → Playwright Crawl → Screenshot Capture → Image Cropping → Document Assembly → Download
```

### Key Constraints

- Screenshots must be **cropped** — no browser chrome, no URL bars, only the relevant data area
- Resolution must be **consistent** regardless of the user's device (Playwright controls viewport)
- The document must follow **Technossus template** (red `#ED2939`, white, black color scheme)
- Both **Word (.docx)** and **PDF** download formats must be supported
- No LLM needed — pure Python automation with Playwright + python-docx

---

## 2. Document Structure (Reference PDF)

The reference PDF ("Market Data - 22th June - Day End.pdf") has **10 pages** with **19 screenshots** arranged as follows:

| Page | Content | Screenshots |
|------|---------|-------------|
| 1 | Header (Date, Time, Market Status) + Nifty Daily Chart + Nifty 15min Chart | 2 |
| 2 | Nifty 5min Chart + Bank Nifty Daily Chart | 2 |
| 3 | Bank Nifty 15min Chart + NSE Market Breadth (Market Statistics + Market Turnover) + Nifty Monthly Expiry title | 2 |
| 4 | Nifty Monthly Expiry Option Chain + Nifty Long Options (Dec 2026) Option Chain | 2 |
| 5 | Nifty Future Data + FII/DII Data + Nifty PCR title | 2 |
| 6 | Nifty PCR (OI + Volume tables) + India VIX & US Market Data + Bitcoin title | 2 |
| 7 | Bitcoin + USD/INR + US Dollar Index title | 2 |
| 8 | US Dollar Index (DXY) + Brent Oil + Gold & Silver title | 2 |
| 9 | Gold & Silver + US Bond Yield (10Y) + India Bond Yield title | 2 |
| 10 | India Bond Yield (10Y) + Footer | 1 |

**Total: 19 unique screenshots from ~10 different websites**

---

## 3. Screenshot Catalog — Sources, URLs, and Capture Strategy

### Screenshot #1: Nifty Daily Chart
- **Source:** Investing.com (TradingView embedded chart)
- **URL:** `https://in.investing.com/indices/s-p-cnx-nifty-advanced-chart`
- **Capture Steps:**
  1. Navigate to URL, wait for chart to load (TradingView iframe)
  2. Enter fullscreen mode on the chart
  3. Switch chart type from Line to **Candlestick** (`#header-toolbar-chart-styles` → select Candles)
  4. Set timeframe to **1D (Daily)** (`#header-toolbar-intervals` → select "1D")
  5. Wait for chart to re-render (~2-3 seconds)
  6. Capture screenshot of the chart area only
- **Crop:** Only the chart canvas + price axis + time axis + volume bars. No page header, no ads, no navigation.
- **Complexity:** HIGH — requires iframe interaction, 3 sequential UI actions before capture

### Screenshot #2: Nifty Chart (15 min)
- **Source:** Investing.com
- **URL:** `https://in.investing.com/indices/s-p-cnx-nifty-advanced-chart`
- **Capture Steps:** Same as #1, but set timeframe to **15 minutes** instead of 1D
- **Crop:** Same as #1

### Screenshot #3: Nifty Chart (5 min)
- **Source:** Investing.com
- **URL:** `https://in.investing.com/indices/s-p-cnx-nifty-advanced-chart`
- **Capture Steps:** Same as #1, but set timeframe to **5 minutes**
- **Crop:** Same as #1

### Screenshot #4: Bank Nifty Chart (Daily)
- **Source:** Investing.com
- **URL:** `https://in.investing.com/indices/bank-nifty-advanced-chart`
- **Capture Steps:** Same as #1 (fullscreen → candles → 1D), different URL
- **Crop:** Same as #1

### Screenshot #5: Bank Nifty Chart (15 min)
- **Source:** Investing.com
- **URL:** `https://in.investing.com/indices/bank-nifty-advanced-chart`
- **Capture Steps:** Same as #4, but set timeframe to **15 minutes**
- **Crop:** Same as #1

### Screenshot #6: NSE Market Breadth (Market Statistics + Market Turnover)
- **Source:** NSE India
- **URL:** `https://www.nseindia.com/` (homepage, scroll down to Market Statistics section)
- **Capture Steps:**
  1. Navigate to NSE homepage (this also establishes required session cookies)
  2. Wait for page to fully load (JavaScript-rendered content)
  3. Scroll down to the **Market Statistics** + **Market Turnover** section
  4. Capture a screenshot of only that section (both tables side by side)
- **Crop:** Only the "Market Statistics" card (Stocks Traded, Advances, Declines, Unchanged, 52-week High/Low, Upper/Lower Circuit, Registered Clients, Market Cap) AND "Market Turnover" table (Equity, Equity Derivatives, Currency Derivatives, etc.)
- **Complexity:** MEDIUM — needs scroll + precise element targeting
- **Anti-bot note:** NSE requires session cookies. Must visit homepage first. Rate limit: max 3-4 requests/minute.

### Screenshot #7: Nifty Monthly Expiry Option Chain (e.g., 30th June)
- **Source:** NSE India — Option Chain
- **URL:** `https://www.nseindia.com/option-chain`
- **Capture Steps:**
  1. Navigate to option chain page (session cookies from previous NSE visit carry over)
  2. Select the **monthly expiry date** from the expiry dropdown (e.g., "30-Jun-2026")
  3. Wait for the chain to reload
  4. **CRITICAL SCROLL:** Scroll the page so that the **yellow ATM partition** (the dividing line between ITM calls on left and ITM puts on right) lands **exactly in the vertical center** of the viewport
  5. Capture the screenshot at this scroll position
- **Crop:** Only the option chain table — no page header, no navigation bar. The yellow partition must be centered.
- **Complexity:** VERY HIGH — the hardest screenshot in the entire project
- **Scroll Strategy:**
  - The ATM strike is the strike closest to the current Nifty spot price
  - The yellow partition appears at this ATM row — calls above are yellow on the left, puts below are yellow on the right
  - **Approach A (API-based):** Fetch the option chain JSON from `/api/option-chain-indices?symbol=NIFTY`, find the ATM strike, count the rows, calculate the pixel offset to center the ATM row
  - **Approach B (DOM-based):** After page loads, use JavaScript to find the ATM row element (it has distinct styling), get its `getBoundingClientRect().top`, then `window.scrollTo()` to center it in the viewport
  - Approach B is recommended for Playwright

### Screenshot #8: Nifty Long Options — Expiry 29th Dec 2026
- **Source:** NSE India — Option Chain
- **URL:** `https://www.nseindia.com/option-chain`
- **Capture Steps:** Same as #7, but select the **December 2026** long-dated expiry from the dropdown
- **Crop:** Same as #7 — ATM partition centered
- **Complexity:** VERY HIGH — same challenge as #7

### Screenshot #9: Nifty Future Data
- **Source:** NSE India — Derivatives
- **URL:** `https://www.nseindia.com/get-quotes/derivatives?symbol=NIFTY`
- **Capture Steps:**
  1. Navigate to the Nifty derivatives page
  2. Wait for data to load
  3. Capture the section showing: Trade Info table (Instrument Type, Expiry, Strike, Open, High, Low, Close, etc.), Order Book (Bid/Ask), Trade Information (Traded Volume, Value, OI), Other Information (Daily Volatility, Annualized Volatility, etc.)
- **Crop:** Only the futures data tables as shown in the reference PDF (page 5 top section)
- **Complexity:** MEDIUM

### Screenshot #10: FII/DII Data
- **Source:** NSE India — Reports
- **URL:** `https://www.nseindia.com/reports/fii-dii`
- **Capture Steps:**
  1. Navigate to FII/DII page
  2. Wait for tables to load
  3. Capture both tables: "FII/FPI & DII trading activity on NSE in Capital Market Segment" AND "FII/FPI & DII trading activity on NSE, BSE and MSEI in Capital Market Segment"
- **Crop:** Only the two FII/DII tables with headers
- **Complexity:** MEDIUM

### Screenshot #11: Nifty PCR (Put-Call Ratio)
- **Source:** Third-party website (likely nseindia.com derivatives page or a site like niftytrader.in)
- **URL:** Based on the PDF screenshot showing "PCR OI" and "PCR Volume" tables with an Expiry Date selector — this appears to be from a dedicated PCR page. Candidate URLs:
  - `https://www.nseindia.com/option-chain` (PCR data is derived from option chain)
  - `https://www.niftytrader.in/nifty-put-call-ratio` (has PCR OI + PCR Volume tables)
- **Capture Steps:**
  1. Navigate to the PCR page
  2. Select the nearest expiry date
  3. Capture the "PCR OI" table (Symbol, Put, Call, Ratio) and "PCR Volume" table
- **Crop:** Only the PCR tables as shown in the PDF (page 6 top)
- **Complexity:** LOW-MEDIUM
- **Note:** The PDF shows a clean table with Expiry Date selector, "PCR OI" section, and "PCR Volume" section. This matches a dedicated PCR page rather than NSE's option chain.

### Screenshot #12: India VIX & US Market Data
- **Source:** Google Finance / Google Search
- **URL:** `https://www.google.com/finance/quote/INDIA_VIX:INDEXNSE`
- **Capture Steps:**
  1. Navigate to Google Finance India VIX page
  2. Wait for the page to load fully
  3. Capture the section showing: VIX value, chart, and "Related markets" panel (Dow Jones, S&P 500, Nasdaq, Russell 2000)
- **Crop:** Only the VIX card with price, mini chart, and Related Markets sidebar. No Google header/footer.
- **Complexity:** LOW-MEDIUM
- **Alternative:** Search `India VIX` on Google and capture the Knowledge Panel card

### Screenshot #13: Bitcoin
- **Source:** Google Finance / Google Search
- **URL:** `https://www.google.com/finance/quote/BTC-INR` or Google Search `Bitcoin price INR`
- **Capture Steps:**
  1. Navigate to Google Finance BTC-INR page or search
  2. Capture the Market Summary card showing: BTC price in INR, chart, converter
- **Crop:** Only the Bitcoin card — price, chart, and converter widget
- **Complexity:** LOW

### Screenshot #14: USD/INR
- **Source:** Google Search
- **URL:** Google Search `USD to INR`
- **Capture Steps:**
  1. Search "USD to INR" on Google
  2. Capture the currency converter card showing "1 United States Dollar equals XX Indian Rupee" with chart and converter
- **Crop:** Only the converter card
- **Complexity:** LOW

### Screenshot #15: US Dollar Index (DXY)
- **Source:** MarketWatch
- **URL:** `https://www.marketwatch.com/investing/index/dxy`
- **Capture Steps:**
  1. Navigate to MarketWatch DXY page
  2. Wait for content to load
  3. Scroll slightly to the section showing: "U.S. Dollar Index (DXY)", current price, chart, Day Range, 52-Week Range
- **Crop:** Only the DXY data section — price, chart, and ranges
- **Complexity:** MEDIUM (MarketWatch may have anti-bot protections)

### Screenshot #16: Brent Oil
- **Source:** Google Finance / Google Search
- **URL:** `https://www.google.com/finance/quote/BZW00:NYMEX` or Google Search `Brent oil price`
- **Capture Steps:**
  1. Navigate to Google Finance Brent page or search
  2. Capture the Market Summary card showing: price in USD, NYMEX: BZW00, chart, Open/High/Low/Prev close data
- **Crop:** Only the Brent Oil card
- **Complexity:** LOW

### Screenshot #17: Gold and Silver
- **Source:** goldprice.org
- **URL:** `https://goldprice.org/gold-price-india.html`
- **Capture Steps:**
  1. Navigate to goldprice.org India page
  2. Wait for the price charts to load
  3. Capture the section showing Gold Price and Silver Price side-by-side with their respective charts
- **Crop:** Only the gold/silver price + chart panels as shown in the PDF (two columns: Gold on left, Silver on right)
- **Complexity:** MEDIUM (need to identify exact DOM elements for the dual-panel layout)

### Screenshot #18: US Bond Yield (10Y)
- **Source:** CNBC
- **URL:** `https://www.cnbc.com/quotes/US10Y`
- **Capture Steps:**
  1. Navigate to CNBC US10Y page
  2. Wait for yield data to load
  3. Capture the section showing: "U.S. 10 Year Treasury", yield percentage, change, chart with timeframe buttons
- **Crop:** Only the Treasury yield card
- **Complexity:** MEDIUM (CNBC may have anti-bot protections)

### Screenshot #19: India Bond Yield (10Y)
- **Source:** Investing.com
- **URL:** `https://www.investing.com/rates-bonds/india-10-year-bond-yield`
- **Capture Steps:**
  1. Navigate to Investing.com India 10Y bond page
  2. Wait for data to load
  3. Capture the section showing: "India 10-Year Bond Yield", yield value, change, and tabs (General, Chart, News & Analysis, Technical, Forum)
- **Crop:** Only the bond yield header section
- **Complexity:** LOW

---

## 4. Technical Challenges & Solutions

### Challenge 1: NSE Option Chain — Centering the ATM Yellow Partition

**Problem:** The option chain has many rows. The yellow ITM partition (ATM strike) must appear exactly in the vertical center of the screenshot.

**Solution — DOM-based scroll targeting:**
```python
# After page loads, inject JavaScript to find and center the ATM row
await page.evaluate('''
    // Find the ATM row — it's where the yellow shading transitions
    // ITM calls (yellow) are above ATM, ITM puts (yellow) are below ATM
    // The ATM row is typically the one with a highlighted/bold strike price
    const rows = document.querySelectorAll('table tr');
    let atmRow = null;
    for (const row of rows) {
        // Look for the row where yellow background transitions
        // or where the strike price matches the spot price
        if (row.classList.contains('atm-strike') || row.getAttribute('data-atm')) {
            atmRow = row;
            break;
        }
    }
    if (atmRow) {
        const rect = atmRow.getBoundingClientRect();
        const viewportHeight = window.innerHeight;
        const targetScroll = window.scrollY + rect.top - (viewportHeight / 2);
        window.scrollTo({ top: targetScroll, behavior: 'instant' });
    }
''')
```

**Fallback — Row-count approach:** Fetch the total number of visible rows, compute the index of the ATM row (near the middle), and scroll to that row's position.

### Challenge 2: Investing.com TradingView Chart Interaction

**Problem:** The chart is inside an iframe. Need to switch to candlestick, change timeframe, and enter fullscreen.

**Solution — iframe-aware Playwright automation:**
```python
# Access the TradingView iframe
chart_frame = page.frame_locator("iframe").first

# Step 1: Switch to Candlestick mode
await chart_frame.locator('#header-toolbar-chart-styles').click()
await chart_frame.locator('div[data-name="candles"]').click()  # or matching menu item

# Step 2: Change timeframe
await chart_frame.locator('#header-toolbar-intervals > button > div').click()
await chart_frame.locator('div[data-role="menuitem"] >> text="1D"').click()

# Step 3: Fullscreen
await chart_frame.locator('[data-name="fullscreen"]').click()

# Step 4: Wait for re-render and capture
await page.wait_for_timeout(3000)
```

**Alternative — Direct TradingView URL approach:**
```
https://www.tradingview.com/chart/?symbol=NSE:NIFTY&interval=D
```
Set interval directly in URL: `D` (daily), `15` (15min), `5` (5min). This avoids UI interaction entirely.

### Challenge 3: Resolution Consistency Across Devices

**Problem:** User's device resolution varies, but screenshots must be consistent.

**Solution:** Playwright controls the viewport independently of the host device:
```python
browser = await playwright.chromium.launch(headless=True)
context = await browser.new_context(
    viewport={"width": 1920, "height": 1080},
    device_scale_factor=2  # Retina-quality screenshots
)
```
This ensures every screenshot is captured at exactly 1920x1080 viewport, regardless of the user's actual screen.

### Challenge 4: Cropping — Removing Browser Chrome and Irrelevant Content

**Problem:** Screenshots must show only the relevant data area, not browser chrome, navigation bars, ads, etc.

**Solution — Element-level screenshots with Playwright:**
```python
# Best approach: screenshot a specific element, not the full page
element = page.locator('.market-statistics-container')
await element.screenshot(path='market_stats.png')
```

**Fallback — Post-capture Pillow cropping:**
```python
from PIL import Image
img = Image.open('full_screenshot.png')
cropped = img.crop((left, top, right, bottom))  # pixel coordinates
cropped.save('cropped_screenshot.png')
```

**Strategy per screenshot type:**
- **Element screenshot** (preferred): For NSE data tables, Google Finance cards, CNBC yield card — target the specific DOM element
- **Full-page screenshot + crop** (fallback): For TradingView charts in fullscreen — capture the viewport and crop edges
- **Viewport screenshot** (for fullscreen charts): When chart is in fullscreen, the entire viewport IS the chart

### Challenge 5: NSE Anti-Bot Protections

**Problem:** NSE blocks automated requests aggressively.

**Solution:**
1. Use Playwright with a real Chromium browser (not headless if needed — `headless=False`)
2. First navigate to `https://www.nseindia.com` to establish session cookies
3. Add realistic headers and user-agent
4. Rate limit to max 3-4 page loads per minute
5. Add `await page.wait_for_timeout(2000)` between navigations
6. If blocked, use `stealth` plugin: `playwright-extra` with `stealth` mode

### Challenge 6: Google Search Cards May Change Layout

**Problem:** Google's knowledge panel layout may vary.

**Solution:** Use Google Finance URLs (`google.com/finance/quote/...`) instead of Google Search for more consistent layouts. These pages have a stable structure.

---

## 5. Technossus Branding Specification

### Colors
| Usage | Color | Hex Code |
|-------|-------|----------|
| Primary accent / borders / headers | Red | `#ED2939` |
| Logo text / body text | Dark Gray | `#616365` |
| Backgrounds / text on dark | White | `#FFFFFF` |
| Text / headings | Black | `#000000` |

### Logo
- **SVG URL:** `https://www.technossus.com/_next/static/media/Technossus_Dark.svg`
- **Design:** Typographic logo with stylized sans-serif letterforms in dark gray, framed by two vertical red bars as bookend accents
- **Placement:** Top-left of document header on every page
- **Size:** Proportional, approximately 150px wide in the document

### Header (Every Page)
- Technossus logo (top-left)
- Document title: "Market Data — [Date] — Day End" (centered or right-aligned)
- Red accent line (`#ED2939`) below the header separating it from content
- Date, Time, and Market Status metadata on the first page

### Footer (Every Page)
- Red accent line (`#ED2939`) above the footer
- Text: **"© 2026 Technossus. All rights reserved."** (centered)
- Page number (right-aligned)
- Font: Professional sans-serif (Calibri, Arial, or Helvetica)

### Document Formatting
- **Page size:** A4 (210mm x 297mm)
- **Margins:** 1 inch (2.54cm) all sides
- **Section titles:** Bold, black, 14pt — e.g., "Nifty : Daily Chart", "NSE Market Breath :"
- **Screenshots:** Centered, full-width within margins, with appropriate spacing above and below
- **Font:** Calibri or Arial, 11pt body, 14pt headings
- **No clutter:** Clean, professional, generous whitespace between sections

---

## 6. Phase-by-Phase Implementation Plan

### Phase 0: ✅ Project Setup & Environment
**Goal:** Set up the project structure, virtual environment, and dependencies.

**Tasks:**
- [ ] Create project directory structure (see Section 9)
- [ ] Set up Python virtual environment
- [ ] Install core dependencies: `playwright`, `python-docx`, `Pillow`, `Flask`/`FastAPI` (for UI)
- [ ] Run `playwright install chromium` to install browser binaries
- [ ] Download Technossus logo SVG/PNG and save locally
- [ ] Create a `.env` file for any configuration (viewport size, output directory, etc.)

**Deliverable:** Working dev environment with all dependencies installed

---

### Phase 1: ✅ Playwright Screenshot Engine — Simple Captures
**Goal:** Build the core screenshot capture module, starting with the easiest screenshots.

**Priority order (easiest first):**
1. **Google Finance pages** (Bitcoin, India VIX, Brent Oil) — simple page load + element screenshot
2. **Google Search cards** (USD/INR) — search + capture knowledge panel
3. **Investing.com bond yield** (India 10Y) — simple page load + element screenshot

**Tasks:**
- [ ] Create `screenshotter/base.py` — base class with Playwright browser management (launch, context, viewport)
- [ ] Create `screenshotter/google_finance.py` — capture Bitcoin, India VIX, Brent Oil from Google Finance
- [ ] Create `screenshotter/google_search.py` — capture USD/INR from Google Search
- [ ] Create `screenshotter/investing_bond.py` — capture India 10Y Bond Yield from Investing.com
- [ ] Create `screenshotter/cnbc.py` — capture US 10Y Bond Yield from CNBC
- [ ] Create `screenshotter/goldprice.py` — capture Gold & Silver from goldprice.org
- [ ] Create `screenshotter/marketwatch.py` — capture US Dollar Index from MarketWatch
- [ ] Implement element-level screenshots with Playwright `locator.screenshot()`
- [ ] Test each capture independently and verify cropping matches the reference PDF

**Deliverable:** Python module that can capture 8 of the 19 screenshots (the "easy" ones)

---

### Phase 2: ✅ Playwright Screenshot Engine — Complex Captures (Investing.com Charts)
**Goal:** Handle the TradingView chart screenshots on Investing.com with fullscreen, candlestick, and timeframe switching.

**Tasks:**
- [ ] Create `screenshotter/investing_chart.py` — TradingView chart automation
- [ ] Implement iframe detection and switching for TradingView charts
- [ ] Implement chart type switching (Line → Candlestick) via `#header-toolbar-chart-styles`
- [ ] Implement timeframe switching (1D, 15min, 5min) via `#header-toolbar-intervals`
- [ ] Implement fullscreen mode activation
- [ ] Capture Nifty 50 charts: Daily, 15min, 5min (3 screenshots from same URL, different timeframes)
- [ ] Capture Bank Nifty charts: Daily, 15min (2 screenshots from different URL)
- [ ] Add wait/retry logic for chart rendering completion
- [ ] Verify captured charts match the reference PDF layout

**Deliverable:** 5 additional chart screenshots (total: 13 of 19)

---

### Phase 3: ✅ Playwright Screenshot Engine — NSE India Captures
**Goal:** Handle the most complex screenshots from NSE India's website, including the option chain with centered ATM partition.

**Tasks:**
- [ ] Create `screenshotter/nse.py` — NSE automation with anti-bot handling
- [ ] Implement session initialization (visit homepage first for cookies)
- [ ] Implement rate limiting (max 3-4 requests/minute with delays between navigations)
- [ ] Implement stealth mode if needed (`playwright-extra` or custom headers)
- [ ] **NSE Market Breadth:** Navigate to homepage → scroll to Market Statistics → capture element
- [ ] **Nifty Future Data:** Navigate to derivatives page → capture futures table
- [ ] **FII/DII:** Navigate to reports page → capture both FII/DII tables
- [ ] **Nifty PCR:** Navigate to PCR data source → capture PCR OI and PCR Volume tables
- [ ] **Option Chain (Monthly Expiry):**
  - Navigate to option chain page
  - Select monthly expiry from dropdown
  - Wait for chain to reload
  - Execute JavaScript to find ATM row and scroll to center it
  - Capture the viewport showing the centered yellow partition
- [ ] **Option Chain (Long Options — Dec 2026):**
  - Same as above but select December 2026 expiry
- [ ] Comprehensive error handling for NSE blocks (retry with fresh session)

**Deliverable:** All 19 screenshots captured and cropped correctly

---

### Phase 4: ✅ Image Processing & Cropping Engine
**Goal:** Build the post-processing pipeline to ensure all screenshots are properly cropped and standardized.

**Tasks:**
- [ ] Create `processor/crop.py` — image cropping and standardization module
- [ ] Define crop regions per screenshot type (element screenshots may not need additional cropping)
- [ ] For full-viewport screenshots, implement smart cropping using Pillow:
  - Remove any remaining browser chrome at edges
  - Standardize padding/margins
- [ ] Implement resolution normalization — all screenshots should have consistent DPI for the Word document
- [ ] Add image optimization (reduce file size without quality loss for the document)
- [ ] Create a configuration file `config/crop_regions.json` mapping each screenshot to its crop parameters

**Deliverable:** All 19 screenshots processed, cropped, and ready for document insertion

---

### Phase 5: ✅ Document Generator — Word Document (.docx)
**Goal:** Build the Word document generator with Technossus branding.

**Tasks:**
- [ ] Create `generator/docx_builder.py` — Word document assembly module using `python-docx`
- [ ] Implement Technossus header:
  - Logo image (top-left)
  - Red accent line border below header
  - Document title
- [ ] Implement Technossus footer:
  - Red accent line border above footer
  - "© 2026 Technossus. All rights reserved." (centered)
  - Page numbers (right-aligned)
- [ ] Implement first page metadata block: Date, Time, Market Status
- [ ] Implement section titles (bold, black, 14pt) for each screenshot
- [ ] Implement image insertion:
  - Full-width within margins
  - Proper spacing above/below
  - Maintain aspect ratio
- [ ] Implement page breaks at logical boundaries (match reference PDF layout)
- [ ] Implement dynamic date in title ("Market Data — {today's date} — Day End")
- [ ] Test output matches reference PDF structure

**Deliverable:** Professional Word document matching the reference PDF layout with Technossus branding

---

### Phase 6: ✅ PDF Export
**Goal:** Add PDF export capability.

**Tasks:**
- [ ] Evaluate PDF generation approach:
  - **Option A:** Use `docx2pdf` to convert the Word document to PDF (simplest, requires LibreOffice on server)
  - **Option B:** Use `reportlab` or `fpdf2` to generate PDF directly (more control, more code)
  - **Option C:** Use Playwright to print a styled HTML page to PDF
- [ ] Implement the chosen PDF generation approach
- [ ] Ensure PDF preserves all formatting, images, headers, footers from the Word document
- [ ] Test PDF output quality and compare with the Word document

**Deliverable:** PDF export alongside Word document

---

### Phase 7: ✅ Orchestrator — Screenshot Pipeline Manager
**Goal:** Build the orchestration layer that manages the entire capture pipeline.

**Tasks:**
- [ ] Create `orchestrator/pipeline.py` — main pipeline manager
- [ ] Implement screenshot selection (user picks which screenshots to capture)
- [ ] Implement sequential execution with proper ordering:
  1. NSE homepage first (for session cookies)
  2. Then NSE sub-pages (Market Breadth → Option Chain → Futures → FII/DII → PCR)
  3. Investing.com charts (Nifty → Bank Nifty, reuse browser context)
  4. Google Finance pages (batch — fast)
  5. Other pages (MarketWatch, CNBC, goldprice.org)
- [ ] Implement progress tracking (percentage complete, current task)
- [ ] Implement error handling and retry logic per screenshot
- [ ] Implement timeout handling (skip a screenshot if it fails after N retries)
- [ ] Implement logging for debugging

**Deliverable:** Robust pipeline that captures all selected screenshots in optimal order

---

### Phase 8: ✅ Web UI — Modern React Single-Page App
**Goal:** A genuinely beautiful, modern, animated UI — not a plain form. Simple to use, but
visually striking (gradients, glassmorphism, motion). Dark premium aesthetic with the
Technossus red (`#ED2939`) as the hero accent.

**Stack (chosen & implemented — replaces the original "simple Flask page" idea):**
- **Frontend:** React 18 + Vite + TypeScript + **Tailwind CSS** + **Framer Motion** (animations)
  + lucide-react (icons). Lives in `frontend/`.
- **Backend:** lean **Flask JSON API** (`app.py`) — the Playwright/Word pipeline is Python, so a
  Python server is required. Flask also serves the built React app from `frontend/dist`, so the
  whole product runs with **one command** (`python app.py`). In dev, Vite (`npm run dev`) proxies
  `/api` to Flask. (Note: the project path contains `&`, which breaks npm's `.bin` shim — the
  npm scripts call `node node_modules/vite/bin/vite.js` directly to work around this.)

**Design — three animated stages (Framer Motion AnimatePresence):**
1. **Select** — gradient hero headline, animated aurora background + grid texture, three
   glassmorphic category cards (Charts / NSE Data / Global Markets) with toggle item cards
   showing each source; live "N of 19 selected", Select-all / Clear, format chips
   (Word / PDF), market-status toggle, and a gradient "Generate Report" CTA.
2. **Progress** — animated circular SVG progress ring (%), live status message, and a per-item
   grid where each screenshot flips pending → capturing → done / failed in real time.
3. **Result** — spring-animated success badge, Word + PDF download cards, a graceful list of
   any failed items, and "Generate another".

**Backend API endpoints (implemented):**
- `GET  /api/catalog` — grouped screenshot catalog (drives the UI dynamically)
- `POST /api/generate` — starts a background job (threaded), returns `{task_id}`
- `GET  /api/status/<task_id>` — overall % + message + per-screenshot state (UI polls @1.2s)
- `GET  /api/download/<task_id>/<fmt>` — downloads the finished docx / pdf

**Robustness handled:**
- Per-screenshot failures never abort the run — recorded and shown; doc gets a placeholder.
- Generation runs in a daemon thread with a Windows Proactor event loop (Playwright) and
  `pythoncom.CoInitialize()` for the docx→pdf COM call in the worker thread.
- Job state survives the browser closing (in-memory task store; re-poll/re-download by id).

**Run:** `cd frontend && npm install && npm run build` (once) → `python app.py` → open
`http://127.0.0.1:5000`. Verified end-to-end: select → live progress → Word + PDF downloads.

**Deliverable:** A modern, animated, single-command web app for end-to-end report generation. ✅

---

### Phase 9: ✅ Testing & Polish (local-only — no deployment)
**Goal:** End-to-end testing, edge-case handling, and polish for **local use** (deployment
was explicitly descoped by the user — runs locally only).

**Done:**
- [x] End-to-end testing: full pipeline run (capture → process → docx → pdf) verified.
- [x] Market status (Open / Closed) selectable in the UI and shown on the cover.
- [x] **Graceful degradation / NO-FALLBACK:** every capture confirms the live target loaded;
      if not, it reports **FAILED** (never substitutes stale/fallback data). Failed items show
      as labelled placeholders in the report and as "failed" in the UI.
- [x] Edge cases handled: site blocking (Cloudflare / NSE rate-limit → isolated contexts;
      bond/DXY header missing → FAILED), layout changes (element-anchored captures),
      per-screenshot timeouts that never abort the whole run.
- [x] **Performance / memory:** `DEVICE_SCALE_FACTOR=1` (4× less image memory — fixed an OOM
      that was killing the dev server); PDF conversion runs with a hard timeout so a Word/COM
      hang can never freeze the report; the .docx is always produced even if PDF is skipped.
- [x] Config-driven: URLs / catalog in `config/screenshots.json`, settings in `config/settings.py`.
- [x] User guide / run commands: `README.md` (two-terminal backend + frontend run).

**Descoped (per user):** Dockerfile / containerized deployment — not needed, local-only.

**Known limitation:** `Nifty Long Options (Dec 2026)` reports FAILED — NSE doesn't re-render its
option-chain table for long-dated expiries via the dropdown, so we never show a wrong expiry.

**Deliverable:** Polished, locally-runnable application. ✅

---

## 7. Technology Stack

| Component | Technology | Purpose |
|-----------|-----------|---------|
| Browser Automation | **Playwright** (Python) | Navigate websites, interact with UI, capture screenshots |
| Web Crawling (Fallback) | **Crawl4AI** (optional) | If pages are too heavy for pure Playwright |
| Image Processing | **Pillow** (PIL) | Crop, resize, and optimize screenshots |
| Word Document | **python-docx** | Generate .docx files with formatting, images, headers, footers |
| PDF Generation | **docx2pdf** (MS Word COM; `pythoncom.CoInitialize` in worker thread) | Convert Word → PDF |
| Backend API | **Flask** (JSON API; also serves the built frontend) | `/api/catalog`, `/generate`, `/status`, `/download` |
| Frontend | **React 18 + Vite + TypeScript + Tailwind CSS + Framer Motion** + lucide-react | Modern animated single-page UI (in `frontend/`) |
| Anti-Detection | **Fresh isolated browser contexts per capture** | Defeats investing.com Cloudflare + NSE ERR_HTTP2 rate-limit |
| Task Queue | **threading** (daemon worker + in-memory task store) | Background capture; UI polls `/api/status` |

### Python Dependencies
```
playwright>=1.40
python-docx>=0.8.11
Pillow>=10.0
flask>=3.0       # or fastapi + uvicorn
docx2pdf>=0.1.8  # for PDF conversion
requests>=2.31   # for API calls (optional)
```

---

## 8. UI Design — User Flow

```
┌─────────────────────────────────────────────────┐
│           Market Data Report Generator           │
│            ── Technossus ──                      │
├─────────────────────────────────────────────────┤
│                                                  │
│  Select Screenshots to Include:                  │
│                                                  │
│  [✓] Select All    [ ] Deselect All              │
│                                                  │
│  📊 Charts                                       │
│  [✓] Nifty Daily Chart                           │
│  [✓] Nifty 15min Chart                           │
│  [✓] Nifty 5min Chart                            │
│  [✓] Bank Nifty Daily Chart                      │
│  [✓] Bank Nifty 15min Chart                      │
│                                                  │
│  📈 NSE Data                                     │
│  [✓] NSE Market Breadth                          │
│  [✓] Nifty Monthly Expiry Option Chain           │
│  [✓] Nifty Long Options (LEAPS)                  │
│  [✓] Nifty Future Data                           │
│  [✓] FII/DII Data                                │
│  [✓] Nifty PCR (Put-Call Ratio)                  │
│                                                  │
│  🌍 Global Markets                               │
│  [✓] India VIX & US Market Data                  │
│  [✓] Bitcoin                                     │
│  [✓] USD/INR                                     │
│  [✓] US Dollar Index (DXY)                       │
│  [✓] Brent Oil                                   │
│  [✓] Gold & Silver                               │
│  [✓] US Bond Yield (10Y)                         │
│  [✓] India Bond Yield (10Y)                      │
│                                                  │
│  Download Format:                                │
│  (•) Word (.docx)  ( ) PDF  ( ) Both             │
│                                                  │
│  [ 🚀 Generate Report ]                          │
│                                                  │
├─────────────────────────────────────────────────┤
│  Progress: ████████░░░░░░░░ 8/19 (42%)          │
│  Currently capturing: Nifty Future Data...       │
│  Estimated time remaining: ~2 minutes            │
└─────────────────────────────────────────────────┘
```

---

## 9. File & Folder Structure

```
market-data-report-generator/
├── app.py                          # Main Flask/FastAPI application entry point
├── config/
│   ├── settings.py                 # Global settings (viewport, timeouts, paths)
│   ├── screenshots.json            # Screenshot definitions (name, URL, type, crop params)
│   └── branding.py                 # Technossus colors, fonts, logo path
├── screenshotter/
│   ├── __init__.py
│   ├── base.py                     # Base class: browser launch, context, viewport
│   ├── investing_chart.py          # TradingView charts on Investing.com
│   ├── investing_bond.py           # India Bond Yield on Investing.com
│   ├── nse.py                      # All NSE India pages (option chain, futures, FII/DII, market breadth)
│   ├── google_finance.py           # Google Finance pages (VIX, Bitcoin, Brent, USD/INR)
│   ├── cnbc.py                     # CNBC US Bond Yield
│   ├── marketwatch.py              # MarketWatch DXY
│   └── goldprice.py                # goldprice.org Gold & Silver
├── processor/
│   ├── __init__.py
│   └── crop.py                     # Image cropping & standardization
├── generator/
│   ├── __init__.py
│   ├── docx_builder.py             # Word document assembly with Technossus branding
│   └── pdf_builder.py              # PDF export
├── orchestrator/
│   ├── __init__.py
│   └── pipeline.py                 # Main pipeline: selection → capture → process → generate
├── static/
│   ├── css/
│   │   └── style.css               # UI styling (Technossus colors)
│   ├── js/
│   │   └── app.js                  # Frontend logic (checkboxes, progress, download)
│   └── images/
│       └── technossus_logo.png     # Technossus logo for document header
├── templates/
│   └── index.html                  # Main UI page
├── output/                         # Generated documents (gitignored)
├── screenshots/                    # Captured screenshots (gitignored)
├── requirements.txt                # Python dependencies
├── .env                            # Environment configuration
├── .gitignore
└── README.md
```

---

## Summary of Execution Order

When the user clicks "Generate Report," the pipeline executes in this optimal order:

1. **Launch Playwright browser** with 1920x1080 viewport
2. **NSE India session** (must be first — establishes cookies):
   - Visit nseindia.com homepage
   - Capture Market Breadth (scroll to Market Statistics section)
   - Navigate to Option Chain → Monthly Expiry → Center ATM → Capture
   - Navigate to Option Chain → Long Options (Dec 2026) → Center ATM → Capture
   - Navigate to Nifty Futures → Capture
   - Navigate to FII/DII → Capture
   - Navigate to PCR page → Capture
3. **Investing.com charts** (reuse context, change timeframes):
   - Nifty 50: Fullscreen → Candles → 1D → Capture → 15min → Capture → 5min → Capture
   - Bank Nifty: Fullscreen → Candles → 1D → Capture → 15min → Capture
4. **Google Finance** (fast, parallel-safe):
   - India VIX, Bitcoin, Brent Oil (3 pages)
5. **Google Search**: USD/INR
6. **Other sites**: MarketWatch (DXY), CNBC (US10Y), goldprice.org (Gold/Silver), Investing.com (India Bond)
7. **Process all images** (crop, standardize)
8. **Generate document** (Word and/or PDF)
9. **Serve download** to user

**Estimated total time:** ~3-5 minutes for all 19 screenshots (depending on website load times and NSE rate limiting)
