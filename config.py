"""
config.py - one place for filesystem paths and environment-driven settings.

Two problems this solves:

1. Paths. Every module used to build paths like "data/TCS.csv" relative to
   the CURRENT WORKING DIRECTORY, which meant the backend only worked if
   you happened to launch it from the repository root. Paths here are
   anchored to this file's location instead, so the app works no matter
   where it's started from.

2. Provider selection. Which market-data provider is active is a
   deployment decision, not a code decision - so it's read from an
   environment variable rather than hardcoded in the analysis code.

Nothing here contains credentials. Secrets are read from the environment
(optionally via a local .env file, which is gitignored) - see .env.example
for the variable names.
"""

import os
from pathlib import Path

# Load a local .env file if one exists, so `MARKET_DATA_PROVIDER=...` and
# the Zerodha credentials can live in a gitignored file instead of being
# exported by hand every session. Optional: the app works fine without it.
try:
    from dotenv import load_dotenv
except ImportError:  # pragma: no cover - python-dotenv is in requirements.txt
    load_dotenv = None

# ---------------------------------------------------------------------------
# Paths - all anchored to the repository root, never to the caller's CWD.
# ---------------------------------------------------------------------------
PROJECT_ROOT = Path(__file__).resolve().parent
DATA_DIR = PROJECT_ROOT / "data"
API_DIR = PROJECT_ROOT / "api"
MARKET_CAP_CLASSIFICATION_PATH = API_DIR / "market_cap_classification.json"

if load_dotenv is not None:
    load_dotenv(PROJECT_ROOT / ".env")


def price_history_path(symbol):
    """data/{SYMBOL}.csv - daily OHLCV history for one stock."""
    return DATA_DIR / f"{symbol.upper()}.csv"


def fundamentals_path(symbol):
    """data/{SYMBOL}_info.json - company fundamentals for one stock."""
    return DATA_DIR / f"{symbol.upper()}_info.json"


# ---------------------------------------------------------------------------
# Market-data provider selection
# ---------------------------------------------------------------------------
# "yfinance" (default, works with no credentials) or "zerodha" (needs a Kite
# Connect subscription + credentials - see providers/zerodha_provider.py).
#
# Deliberately defaults to yfinance so a fresh clone runs with zero setup.
MARKET_DATA_PROVIDER = os.environ.get("MARKET_DATA_PROVIDER", "yfinance").strip().lower()

# How much daily history to pull when adding/updating a stock. 400 calendar
# days comfortably covers the 50-day moving average plus a full year of
# chart data, without downloading decades of history we never display.
HISTORY_DAYS = int(os.environ.get("HISTORY_DAYS", "400"))

# ---------------------------------------------------------------------------
# Zerodha Kite Connect credentials (NOT required unless MARKET_DATA_PROVIDER=zerodha)
# ---------------------------------------------------------------------------
# These are intentionally read as plain env vars with no defaults. If they're
# absent, ZerodhaProvider refuses to start with a clear message rather than
# silently misbehaving. See README.md for how to obtain them.
ZERODHA_API_KEY = os.environ.get("ZERODHA_API_KEY")
ZERODHA_API_SECRET = os.environ.get("ZERODHA_API_SECRET")

# Kite access tokens expire at 6 AM IST every day (a regulatory requirement,
# not a configurable setting), so this one is expected to change daily. It's
# cached in a gitignored file by the login helper - see providers/zerodha_provider.py.
ZERODHA_ACCESS_TOKEN = os.environ.get("ZERODHA_ACCESS_TOKEN")
ZERODHA_TOKEN_CACHE_PATH = PROJECT_ROOT / ".zerodha_session.json"

# Cached NSE instrument dump (tradingsymbol -> instrument_token). Kite's
# historical endpoint takes numeric instrument tokens, not symbols, so this
# mapping has to be fetched once a day and reused.
ZERODHA_INSTRUMENTS_CACHE_PATH = DATA_DIR / ".zerodha_instruments.json"

# CORS origins the API will accept browser requests from (the Vite dev
# server by default). Comma-separated if you need more than one.
FRONTEND_ORIGINS = [
    origin.strip()
    for origin in os.environ.get(
        "FRONTEND_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
    ).split(",")
    if origin.strip()
]
