# Stock Analyser

A full-stack app for browsing and analysing Indian (NSE-listed) stocks. A Python/FastAPI backend
computes technical indicators and a rule-based rating from historical price data and company
fundamentals; a React/Vite frontend displays that analysis, per-stock charts, and peer/sector
comparisons.

## What it currently does

- Lists all stocks the backend has data for, with current price, sector, and market-cap category.
- For a given stock, computes technical indicators (moving averages, RSI, MACD) from its price
  history and combines them with fundamentals (P/E, EPS, ROE, revenue/earnings growth, debt-to-
  equity, dividend yield) into a technical/momentum/valuation/fundamentals assessment and an
  overall rating with supporting reasons and warnings.
- Serves chart data (1M/6M/1Y/5Y price + moving averages) for the frontend's stock detail chart.
- Classifies stocks into Large/Mid/Small Cap using AMFI's official classification data
  (`api/market_cap_classification.json`).

## Architecture

- **Backend** (`api/main.py`, FastAPI): exposes `/api/stocks`, `/api/stocks/{symbol}`, and
  `/api/stocks/{symbol}/chart`. It does not hold a hardcoded stock list — it discovers stocks by
  scanning `data/` for `{SYMBOL}.csv` + `{SYMBOL}_info.json` pairs on every request.
- **Analysis/scoring** (`analysis.py`, `scoring.py`): pure functions that read a stock's CSV/JSON
  data and compute indicators and ratings. Reused as-is by both the API and the standalone
  acquisition scripts.
- **Stock data acquisition** (`stock_registry.py`, `fetch_data.py`, `company_data.py`,
  `manage_stocks.py`): fetches price history and fundamentals from Yahoo Finance (via `yfinance`)
  and writes them to `data/`. See [How the stock data system works](#how-the-stock-data-system-works)
  below.
- **Frontend** (`frontend/`, React + Vite): calls the backend over HTTP and renders stock lists,
  detail pages, charts, and comparisons. The API base URL is currently hardcoded to
  `http://127.0.0.1:8000` in `frontend/src/pages/Home.jsx`, `Category.jsx`, and `StockDetail.jsx`.

The backend and frontend are independent processes — run both to use the app locally.

## Prerequisites

- Python 3.11+ (developed/tested against a recent CPython 3 release)
- Node.js 18+ and npm
- Internet access (only needed when fetching/updating stock data via `manage_stocks.py`; not
  required just to browse already-committed data)

## Backend

### Install

From the repository root:

```bash
python -m venv .venv
.venv\Scripts\activate      # Windows
# source .venv/bin/activate  # macOS/Linux
pip install -r requirements.txt
```

### Run

Must be run from the **repository root**, not from inside `api/` — the code reads `data/` and
`api/market_cap_classification.json` using paths relative to the process's working directory.

```bash
uvicorn api.main:app --reload
```

The backend listens on **port 8000** (`http://127.0.0.1:8000`). This isn't configurable without
also updating the frontend's `API_BASE_URL` (see [Architecture](#architecture)).

## Frontend

### Install

```bash
cd frontend
npm install
```

### Run

```bash
npm run dev
```

The Vite dev server runs on **port 5173** by default. The backend's CORS configuration only
allows `http://localhost:5173`, so if you change the frontend's port you'll also need to update
`allow_origins` in `api/main.py`.

## How the stock data system works

Every stock the backend can serve is just a pair of files in `data/`:

- `data/{SYMBOL}.csv` — 1 year of daily price history
- `data/{SYMBOL}_info.json` — company fundamentals (P/E, EPS, sector, market cap, etc.)

`api/main.py` discovers available stocks by scanning `data/` for these pairs at request time —
there is no hardcoded stock list anywhere in the app. **Adding a stock only means adding these two
files; it never requires changing any application code.**

`data/` is committed to this repository with a handful of sample stocks (currently HDFCBANK,
INFY, RELIANCE, TCS, WIPRO) so that a fresh clone has usable data and a working app immediately,
without requiring a first fetch run.

### Adding or updating stocks

Use `manage_stocks.py` from the repository root (with the backend's virtualenv active):

```bash
# Add a new stock (fetches price history + fundamentals for the first time)
python manage_stocks.py add SYMBOL

# Re-fetch a stock you already have (overwrites its existing data)
python manage_stocks.py update SYMBOL

# Re-fetch every stock currently in data/
python manage_stocks.py update-all
```

`SYMBOL` is the NSE ticker without the `.NS` suffix, e.g. `TCS`, `INFY`, `WIPRO`. Multiple symbols
can be passed to `add`/`update` at once. Each symbol is fetched independently, so one failure
(e.g. an invalid symbol or a network error) doesn't abort the rest of a batch.

## Project structure

```
.
├── analysis.py                    # loads CSV/JSON, computes technical indicators
├── scoring.py                     # rule-based rating from indicators + fundamentals
├── stock_registry.py              # symbol -> yfinance ticker, discovers known symbols
├── fetch_data.py                  # fetches & saves price history for a symbol
├── company_data.py                # fetches & saves fundamentals for a symbol
├── manage_stocks.py                # CLI: add / update / update-all
├── requirements.txt
├── api/
│   ├── main.py                    # FastAPI app, HTTP endpoints
│   └── market_cap_classification.json
├── data/                          # committed sample stock data (CSV + info JSON pairs)
└── frontend/
    ├── src/
    │   ├── pages/                 # Home, Category, StockDetail
    │   └── components/            # StockCard, StockChart, RatingSummary, etc.
    └── package.json
```

## Limitations

- Price history is limited to the last 1 year (`period="1y"` in `fetch_data.py`); there is no
  longer-range historical data.
- Stock data depends entirely on Yahoo Finance via the `yfinance` package — if Yahoo Finance
  changes its response format or rate-limits requests, fetching/updating stocks will fail until
  addressed.
- Only NSE-listed stocks are supported (tickers are resolved as `{SYMBOL}.NS`); a small override
  table in `stock_registry.py` exists for exceptions but is currently empty.
- Market-cap category lookup depends on a static, offline snapshot of AMFI's classification data
  (`api/market_cap_classification.json`) — a newly added stock not present in that snapshot will
  simply show no market-cap category.
- The frontend's backend URL is hardcoded rather than configurable via environment variables.
