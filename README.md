# Stock Analyser

[![CI](https://github.com/abhiramagaram-180/stock-analyser/actions/workflows/ci.yml/badge.svg)](https://github.com/abhiramagaram-180/stock-analyser/actions/workflows/ci.yml)

A full-stack app for browsing and analysing Indian (NSE-listed) stocks. A Python/FastAPI backend
computes technical indicators and a rule-based rating from historical price data and company
fundamentals; a React/Vite frontend displays that analysis, per-stock charts, and peer/sector
comparisons.

This is a **single-user, local-first tool** — it runs on one machine for one person, reads from
local files, and does not use a database. That is a deliberate choice, not a placeholder for one:
see [Why no database](#why-no-database).

## What it currently does

- Lists all stocks the backend has data for, with current price, sector, and market-cap category.
- For a given stock, computes technical indicators (moving averages, RSI, MACD) from its price
  history and combines them with fundamentals (P/E, EPS, ROE, revenue/earnings growth, debt-to-
  equity, dividend yield) into a technical/momentum/valuation/fundamentals assessment and an
  overall rating with supporting reasons and warnings.
- Reports a **confidence** alongside every rating — a stock with too little history or missing
  fundamentals is labelled "Insufficient Data" rather than given a misleadingly confident score.
- Serves chart data (1M/6M/1Y/5Y price + moving averages) for the stock detail chart.
- Shows sector peers and sector-average P/E and ROE for each stock.
- Classifies stocks into Large/Mid/Small Cap using AMFI's official classification data
  (`api/market_cap_classification.json`).

## Architecture

```
                    ┌──────────────────────┐
                    │   Frontend (React)   │
                    │   fetches over HTTP   │
                    └──────────┬───────────┘
                               │
                    ┌──────────▼───────────┐
                    │   api/main.py         │   HTTP layer only -
                    │   (FastAPI)           │   no analysis logic lives here
                    └──────────┬───────────┘
                               │
              ┌────────────────┼────────────────┐
              │                │                 │
   ┌──────────▼─────────┐  ┌───▼──────────┐  ┌───▼─────────────┐
   │ analysis.py         │  │ scoring.py    │  │ stock_store.py   │
   │ scoring.py           │  │               │  │ (data/ files,     │
   │ technical indicators │  │ rating/score  │  │  caching, atomic  │
   │ - provider-agnostic  │  │               │  │  writes)          │
   └──────────┬──────────┘  └───────────────┘  └──────────────────┘
              │
   ┌──────────▼─────────────────────────────────┐
   │ providers/  (MarketDataProvider interface)   │
   │                                               │
   │   YFinanceProvider   ← ACTIVE by default       │
   │   ZerodhaProvider    ← written, untested,       │
   │                         needs credentials        │
   └───────────────────────────────────────────────┘
```

- **Frontend** (`frontend/`, React + Vite) — calls the backend over HTTP via `frontend/src/api.js`,
  the single place the API base URL is configured. Renders stock lists, detail pages, charts, and
  comparisons. Shows no data it hasn't actually received: there is no mock-data fallback anywhere,
  so what's on screen is always either live or an explicit error/empty state.
- **`api/main.py`** (FastAPI) — the HTTP layer. Exposes `/api/stocks`, `/api/stocks/{symbol}`,
  `/api/stocks/{symbol}/chart`, `/api/stocks/{symbol}/peers`, `/api/meta`, `/api/health`. Contains
  no analysis logic and no provider-specific code — its job is translating HTTP requests into
  calls on the modules below and shaping JSON.
- **`analysis.py` / `scoring.py`** — pure functions: take price data + fundamentals, return
  indicators and a rating. They have no idea whether the data came from yfinance or Zerodha, and
  must stay that way.
- **`stock_store.py`** — the single gateway to everything under `data/`: reading, writing,
  discovery, and caching. See [Data storage](#data-storage).
- **`providers/`** — the market-data abstraction. See [Data providers](#data-providers--zerodha-status)
  below; this is the layer built specifically so Zerodha can replace yfinance later without
  touching analysis, scoring, or the frontend.
- **`manage_stocks.py`, `fetch_data.py`, `company_data.py`, `stock_registry.py`** — the
  acquisition pipeline: fetch data through a provider, write it to `data/`.
- **`config.py`** — the one place paths and environment-driven settings (which provider is active,
  CORS origins, history length) are read. Everything else imports from here rather than reading
  `os.environ` directly.

The backend and frontend are independent processes — run both to use the app locally.

## Prerequisites

- Python 3.11+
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

```bash
uvicorn api.main:app --reload
```

Works from **any working directory** — all paths are anchored to the repository root
(`config.py`), not to wherever the command happens to be run from.

The backend listens on **port 8000** (`http://127.0.0.1:8000`). If you need a different port, also
set `VITE_API_BASE_URL` for the frontend (see below) and add the frontend's origin to
`FRONTEND_ORIGINS` in `.env`.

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

The Vite dev server runs on **port 5173** by default and expects the backend at
`http://127.0.0.1:8000`. To point it somewhere else (a different port, or another machine on your
network):

```bash
VITE_API_BASE_URL=http://192.168.1.50:8000 npm run dev
```

## Data storage

Everything lives in flat files under `data/`, with no database. Here's what's stored, what's
computed on demand, and why:

| Data | Where | Persisted? | Why |
|---|---|---|---|
| Daily price history | `data/{SYMBOL}.csv` | Yes | Fetching this is the slow, rate-limited, network-dependent step. Fetch once, reuse many times. |
| Company fundamentals | `data/{SYMBOL}_info.json` | Yes | Same reasoning — and fundamentals change slowly (quarterly), so re-fetching on every page view would be pure waste. |
| Market-cap classification | `api/market_cap_classification.json` | Yes (committed) | A static AMFI snapshot, converted once from their official spreadsheet. Not stock-specific data, so it lives outside `data/`. |
| Technical indicators (MA, RSI, MACD) | — | **No — computed on request** | Cheap to compute from the stored CSV (milliseconds), and always reflects the latest stored price without a separate cache to invalidate. |
| Overall rating/score | — | **No — computed on request** | Same reasoning; also means a scoring-rule change takes effect immediately, with no stale cached scores anywhere. |
| Stock list for `/api/stocks` | In-memory, per process | Cached, not persisted | Rebuilt only when `data/` actually changes (checked via file mtimes) — see [Performance](#performance--how-opening-a-stock-works). |

`data/` currently ships with 15 real, committed stocks so the app works immediately after a clone
— no first-run fetch required. See [Adding or updating stocks](#adding-or-updating-stocks).

### Why no database

The access pattern here is: read one stock's file, occasionally overwrite it wholesale, list a
directory. There are no joins, no concurrent writers (one person, running the CLI by hand), and no
cross-stock queries that aren't already satisfied by scanning `data/` plus a small in-memory cache.
Flat files plus the caching in `stock_store.py` cover that well, with far less operational
overhead than running a database server for a single user.

**When this would change:** if the app ever needs to *query across* stocks in ways a directory
listing can't answer cheaply — e.g. "rank all 2,000 tracked stocks by 30-day RSI change" — that's
the point to introduce a database (most likely SQLite, still no server to run). Nothing in the
current app does that, so it hasn't been added.

## Data providers & Zerodha status

Market data is fetched through a small interface (`providers/base.py`) so the analysis engine
never depends on a specific source:

```
MarketDataProvider (interface)
    ├── YFinanceProvider   — ACTIVE. No credentials needed. Default.
    └── ZerodhaProvider    — written against Kite Connect's documented API,
                              but NEVER RUN against a live account.
                              Inactive until you configure credentials.
```

**Fundamentals are separate on purpose.** Kite Connect is a trading API — it has no endpoint for
P/E, EPS, ROE, sector, or market cap. `FundamentalsProvider` is therefore its own interface with
only one implementation (`YFinanceFundamentalsProvider`), and it is expected to **stay** on
yfinance even after Zerodha becomes the price provider.

### Current status: yfinance is active

Right now, with no configuration, the app uses `yfinance` for both prices and fundamentals. This
requires no account, no API key, and no setup — which is exactly why it stays the default.

### Switching to Zerodha (not done yet — no credentials exist)

Nothing about Zerodha has been tested against a real account. `providers/zerodha_provider.py` is
written from Kite Connect's published v3 documentation, but treat it as **untested code**, not a
working integration, until someone actually runs it. To try it:

1. **Get Zerodha API access.** You need an active Zerodha trading account and a Kite Connect app,
   created at [developers.kite.trade](https://developers.kite.trade/). As of writing, execution
   APIs are free for personal use, but live market data and historical data both require a paid
   Kite Connect subscription (~₹500/month at the time this was written — verify current pricing,
   it has changed before). This is a real ongoing cost, not a one-time setup fee.
2. **Install the optional dependency** (not in `requirements.txt`, since it's unused by default):
   ```bash
   pip install kiteconnect
   ```
3. **Copy `.env.example` to `.env`** and fill in `ZERODHA_API_KEY` and `ZERODHA_API_SECRET`.
4. **Log in daily.** Kite access tokens expire at **6 AM IST every day** — this is a SEBI
   regulatory requirement, not a setting, and there is no permanent token available at any price.
   Run:
   ```bash
   python zerodha_login.py
   ```
   which opens a browser login flow and caches the resulting token in `.zerodha_session.json`
   (gitignored) for the rest of the day.
5. **Switch the provider**, in `.env`:
   ```
   MARKET_DATA_PROVIDER=zerodha
   ```

If any of this isn't done — no `kiteconnect` install, no API key, no fresh login — `manage_stocks.py`
fails **immediately with a clear message** ("No valid Zerodha access token. Run `python
zerodha_login.py`.") rather than crashing or silently falling back. The **yfinance path is
completely unaffected** by any of this; it keeps working whether or not Zerodha is ever configured.

### What still depends on yfinance right now

- **Prices** — until Zerodha credentials exist and `MARKET_DATA_PROVIDER=zerodha` is actually
  tested end-to-end.
- **Fundamentals** — permanently, by design. Kite Connect has no fundamentals data at all.

## Adding or updating stocks

```bash
# Add a new stock (fetches price history + fundamentals for the first time)
python manage_stocks.py add SYMBOL

# Re-fetch a stock you already have (overwrites its existing data)
python manage_stocks.py update SYMBOL

# Re-fetch every stock currently in data/
python manage_stocks.py update-all

# List every stock currently tracked, and flag any incomplete ones
python manage_stocks.py list
```

`SYMBOL` is the NSE ticker without the `.NS` suffix, e.g. `TCS`, `INFY`, `HDFCBANK`. Multiple
symbols can be passed to `add`/`update` at once. **Adding a stock never requires an application
code change** — the backend discovers whatever's in `data/` on the next request.

Each symbol is fetched independently: one bad ticker or one network hiccup doesn't abort the rest
of a batch, and a partial failure (price history fetched, fundamentals failed) leaves what
succeeded in place so a retry only redoes what actually broke.

## Performance — how opening a stock works

The home page and category pages never run technical analysis. Opening the app:

1. `GET /api/stocks` returns name, sector, market cap, and current price for every stock — all
   values already sitting in the stored files. The current price is read via a **tail-read of the
   last CSV row**, not a full parse, so this stays cheap no matter how much history a stock has.
2. That list is **cached in memory**, keyed on a fingerprint of `data/` (every file's name, size,
   and modified time). It's rebuilt only when a file actually changes — i.e. after
   `manage_stocks.py add/update` — so repeat page loads cost a handful of `stat()` calls, not a
   re-read of every file.

Clicking into one stock is the only point where real analysis runs — moving averages, RSI, MACD,
and the scoring rules — for **that one stock only**. This is what keeps the app responsive as the
universe grows from 15 stocks toward hundreds: the cost of the home page doesn't scale with the
number of stocks, and the cost of opening a stock is constant, not cumulative.

Peer/sector comparison also used to be an N+1 problem (fetch the whole list, then a full analysis
per sector peer) — it's now one endpoint (`/api/stocks/{symbol}/peers`) computed from data already
in the cache, so a sector with 50 stocks costs the same one request as a sector with 3.

## Development & testing

Install the development tools (pytest, ruff) on top of the normal requirements:

```bash
pip install -r requirements-dev.txt
```

**Backend** (from the repository root):

```bash
pytest                       # run all tests (no network, never touches data/)
pytest --cov=.               # ...with a coverage report
ruff check .                 # lint
```

**Frontend** (from `frontend/`):

```bash
npm test                     # vitest unit tests
npm run lint
npm run build
```

How the tests are built:

- **No network, no real data.** Tests run against a throwaway temp `data/` directory and
  *fake* providers, so they are fast (seconds), deterministic, and can never corrupt your stocks.
- **What's covered:** the scoring rules (including boundary values), indicator maths, the storage
  layer (malformed files, crash-safe writes, caching), every API endpoint and error path, both
  data providers, and the `manage_stocks.py` add/update/update-all workflow.
- **Zerodha tests use a fake Kite client.** They verify our own code (config checks, token expiry,
  data conversion) but do *not* prove the live Zerodha API works.
- **CI:** GitHub Actions (`.github/workflows/ci.yml`) runs lint, tests and the frontend build on
  every push and pull request.

## Project structure

```
.
├── config.py                      # paths, provider selection, env-driven settings
├── analysis.py                    # technical indicators (provider-agnostic)
├── scoring.py                     # rule-based rating from indicators + fundamentals
├── stock_store.py                 # data/ file I/O, caching, atomic writes
├── stock_registry.py              # symbol normalisation + validation
├── fetch_data.py                  # fetches & saves price history via a provider
├── company_data.py                # fetches & saves fundamentals via a provider
├── manage_stocks.py                # CLI: add / update / update-all / list
├── zerodha_login.py                # daily Kite Connect login helper
├── requirements.txt
├── requirements-dev.txt            # pytest, ruff (development only)
├── pyproject.toml                 # pytest + ruff configuration
├── .env.example                    # documents every optional env var
├── providers/
│   ├── base.py                     # MarketDataProvider / FundamentalsProvider interfaces
│   ├── yfinance_provider.py        # ACTIVE - prices + fundamentals
│   └── zerodha_provider.py         # written, untested - prices only
├── api/
│   ├── main.py                     # FastAPI app, HTTP endpoints
│   └── market_cap_classification.json
├── data/                           # committed real stock data (CSV + info JSON pairs)
├── tests/                          # pytest suite (fake providers, temp data dirs)
├── .github/workflows/ci.yml        # CI: lint + tests + build on every push
└── frontend/
    ├── src/
    │   ├── api.js                  # the one place the backend URL is configured
    │   ├── pages/                  # Home, Category, StockDetail
    │   ├── components/             # StockCard, StockChart, StateMessage, etc.
    │   └── utils/                  # format.js, ratingStyles.js
    └── package.json
```

## Deployment

Nothing about this app requires cloud infrastructure — it's designed to run on one machine for one
person. If you eventually want it reachable from elsewhere on your home network:

1. Run the backend as above; note the machine's LAN IP.
2. Run the frontend with `VITE_API_BASE_URL=http://<that-ip>:8000 npm run build`, then serve
   `frontend/dist/` with any static file server.
3. Add that machine's address to `FRONTEND_ORIGINS` in the backend's `.env`.

That's it — no containers, no database server, no reverse proxy required for a single-user
setup. If you outgrow this later (multiple users, always-on hosting), that's a deliberately
separate decision from what's built here.

## Limitations

- **Zerodha integration is unverified.** It's written against the documented API but has never
  run against a real account. Treat it as a starting point, not a tested feature.
- **Manual daily login for Zerodha.** Kite access tokens expire every day at 6 AM IST by
  regulation — there's no way around a human re-authenticating once a day if Zerodha is in use.
- **Price history depth** is whatever `HISTORY_DAYS` in `.env` requests (400 days by default) —
  there's no multi-year archive.
- **yfinance is unofficial** and can break if Yahoo Finance changes its response format or starts
  rate-limiting more aggressively; there's no SLA behind it.
- **Only NSE-listed stocks** are supported (tickers resolve as `{SYMBOL}.NS` for yfinance,
  `NSE:{SYMBOL}` for Zerodha); a small override table in each provider exists for exceptions but
  is currently empty.
- **Market-cap classification is a static snapshot** (`api/market_cap_classification.json`) from
  AMFI's own periodic categorisation — a newly listed or newly added stock may not appear in it
  yet, and will simply show no Large/Mid/Small Cap label until AMFI republishes and the file is
  regenerated.
- **Ratings are a simple, explainable rule set** (see `scoring.py`), not a predictive model —
  they're meant to summarise available data clearly, not to forecast future performance. This is
  not financial advice.
- **No authentication.** The backend accepts requests from anyone who can reach it — fine for
  `localhost`, worth knowing before exposing it beyond your own network.
