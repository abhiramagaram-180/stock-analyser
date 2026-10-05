"""
api/main.py - the HTTP layer.

This file's job is narrow on purpose: translate HTTP requests into calls on
the existing analysis/scoring functions and shape the results into JSON. It
contains no analysis logic and no knowledge of where market data comes from.

Two things worth knowing about how it scales:

1. /api/stocks never runs the analysis pipeline. It returns only cheap,
   already-stored fields plus the latest close (read via a tail-read, not a
   full CSV parse). Running indicators for every stock just to draw a list
   is exactly what would break at a few hundred stocks.

2. That list is cached against a signature of the data/ directory, so
   repeated requests cost one stat() per file and nothing else. The cache
   invalidates itself the moment any file is added, removed or rewritten -
   so `manage_stocks.py update-all` is picked up with no restart.
"""

import json
import sys
from pathlib import Path

import pandas as pd
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

# The project root must be importable regardless of where uvicorn was
# launched from, so `import config` works whether you run it from the repo
# root or anywhere else.
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from analysis import calculate_indicators  # noqa: E402
from config import (  # noqa: E402
    FRONTEND_ORIGINS,
    MARKET_CAP_CLASSIFICATION_PATH,
    MARKET_DATA_PROVIDER,
)
from providers import (  # noqa: E402
    ProviderNotConfigured,
    get_fundamentals_provider,
    get_market_data_provider,
)
from scoring import analyze_stock  # noqa: E402
from stock_store import (  # noqa: E402
    DATA_DIR,
    DataFileError,
    discover_symbols,
    is_price_file_valid,
    latest_close,
    load_fundamentals,
    load_price_history,
)

app = FastAPI(
    title="Stock Analyser API",
    description="Technical and fundamental analysis for NSE-listed stocks.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=FRONTEND_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------------------
# Market-cap classification (Large/Mid/Small Cap)
# ---------------------------------------------------------------------------
# Loaded once at import time - ~2,300 entries, so re-reading per request
# would be pure waste.
#
# This is a lookup TABLE, not our stock universe. A symbol appearing here
# does NOT make it available in the app; only a data/ file pair does.
#
# Source: AMFI's "Average Market Capitalization of listed companies"
# (SEBI's Oct 2017 categorisation), converted from the official .xlsx once,
# offline. See README for how to regenerate it if AMFI republishes.
def _load_market_cap_classification():
    try:
        with open(MARKET_CAP_CLASSIFICATION_PATH, "r", encoding="utf-8") as file:
            return json.load(file)
    except (OSError, json.JSONDecodeError) as error:
        # A missing/corrupt classification file degrades the app (no
        # Large/Mid/Small labels) but must not stop it from starting - every
        # other feature still works without it.
        print(f"WARNING: could not load market cap classification: {error}")
        return {}


MARKET_CAP_CLASSIFICATION = _load_market_cap_classification()


def get_market_cap_category(symbol):
    """
    Large/Mid/Small Cap for an NSE symbol, or None if AMFI hasn't
    classified it (newly listed, BSE-only, etc.). Never invents a category.
    """
    entry = MARKET_CAP_CLASSIFICATION.get(symbol.upper())
    return entry.get("market_cap_category") if entry else None


def get_company_name(symbol):
    """
    Display name for a symbol, preferring AMFI's real company name
    ("Tata Consultancy Services Ltd.") over the bare symbol. Falls back to
    the symbol itself - the stored fundamentals only record "Company":
    "TCS", so there's nothing better to offer.
    """
    entry = MARKET_CAP_CLASSIFICATION.get(symbol.upper())
    if entry and entry.get("name"):
        return entry["name"].strip()
    return symbol


# ---------------------------------------------------------------------------
# Cached stock list
# ---------------------------------------------------------------------------
_stock_list_cache = {"signature": None, "value": None}


def _data_dir_signature():
    """
    A cheap fingerprint of data/: every file's name, size and mtime.

    Comparing this is enough to know whether the cached listing is still
    valid, and costs one stat() per file rather than a full parse.
    """
    if not DATA_DIR.exists():
        return ()

    entries = []
    for path in sorted(DATA_DIR.glob("*.csv")) + sorted(DATA_DIR.glob("*_info.json")):
        try:
            stat = path.stat()
        except OSError:
            continue
        entries.append((path.name, stat.st_mtime_ns, stat.st_size))
    return tuple(entries)


def _build_stock_list():
    """
    One entry per stock that has BOTH a price CSV and a fundamentals JSON.

    Deliberately excludes rating/score: those require the full indicator +
    scoring pipeline per stock, which is what /api/stocks/{symbol} is for.
    """
    available = []

    for symbol in discover_symbols():
        # Structural check first (header only, no parse): skips a file that
        # isn't price data at all, so it never becomes a priceless ghost
        # entry that 422s the moment someone clicks it.
        if not is_price_file_valid(symbol):
            continue

        # An incomplete or malformed pair is skipped rather than served
        # half-populated - and crucially, rather than breaking the whole
        # listing for every other stock.
        try:
            fundamentals = load_fundamentals(symbol)
        except (FileNotFoundError, DataFileError):
            continue

        entry = {
            "symbol": symbol,
            "name": get_company_name(symbol),
            "sector": fundamentals.get("Sector"),
            "industry": fundamentals.get("Industry"),
            "market_cap": fundamentals.get("Market Cap"),
            "market_cap_category": get_market_cap_category(symbol),
        }

        # Only set the key when there's a real number. The frontend treats a
        # missing key as "don't show a price"; an explicit null would make it
        # try to format nothing.
        price = latest_close(symbol)
        if price is not None:
            entry["current_price"] = price

        available.append(entry)

    return available


def get_stock_list():
    """Returns the cached stock list, rebuilding it only when data/ changes."""
    signature = _data_dir_signature()
    if _stock_list_cache["signature"] != signature:
        _stock_list_cache["value"] = _build_stock_list()
        _stock_list_cache["signature"] = signature
    return _stock_list_cache["value"]


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------
@app.get("/api/health")
def health():
    """Liveness check - useful for confirming the backend is up."""
    return {"status": "ok"}


@app.get("/api/meta")
def meta():
    """
    Describes how the backend is currently configured.

    The frontend uses this to tell the user which market-data provider is
    actually in use, so "where did this number come from?" always has an
    answer visible in the UI rather than only in a config file.
    """
    market_provider = get_market_data_provider()
    fundamentals_provider = get_fundamentals_provider()

    provider_ready = True
    provider_message = None
    try:
        market_provider.ensure_ready()
    except ProviderNotConfigured as error:
        provider_ready = False
        provider_message = str(error)

    stocks = get_stock_list()

    return {
        "stock_count": len(stocks),
        "market_data_provider": {
            "name": market_provider.name,
            "display_name": market_provider.display_name,
            "configured": MARKET_DATA_PROVIDER,
            # False means new data can't be FETCHED right now. Already-stored
            # data still serves fine - the two are independent.
            "ready": provider_ready,
            "message": provider_message,
        },
        "fundamentals_provider": {
            "name": fundamentals_provider.name,
            "display_name": fundamentals_provider.display_name,
        },
        "market_cap_classification_loaded": bool(MARKET_CAP_CLASSIFICATION),
    }


@app.get("/api/stocks")
def list_stocks():
    """
    Every stock this backend can serve.

    The data/{SYMBOL}.csv + data/{SYMBOL}_info.json pair is the ONLY source
    of truth for which stocks exist - not a hardcoded list, and not the AMFI
    classification file. Dropping a new pair into data/ makes the stock
    appear here automatically, with no code change and no restart.
    """
    return get_stock_list()


def _analyse(symbol):
    """
    Runs the full pipeline for one symbol, translating storage failures into
    proper HTTP errors instead of 500s.
    """
    try:
        df = load_price_history(symbol)
    except FileNotFoundError as error:
        raise HTTPException(
            status_code=404, detail=f"No price data found for '{symbol}'."
        ) from error
    except DataFileError as error:
        raise HTTPException(
            status_code=422,
            detail=f"Price data for '{symbol}' could not be read: {error}",
        ) from error

    try:
        fundamentals = load_fundamentals(symbol)
    except FileNotFoundError as error:
        raise HTTPException(
            status_code=404, detail=f"No company data found for '{symbol}'."
        ) from error
    except DataFileError as error:
        raise HTTPException(
            status_code=422,
            detail=f"Company data for '{symbol}' could not be read: {error}",
        ) from error

    indicators = calculate_indicators(df)
    analysis = analyze_stock(indicators, fundamentals)
    return df, fundamentals, indicators, analysis


@app.get("/api/stocks/{stock_name}")
def get_stock_analysis(stock_name: str):
    stock_name = stock_name.strip().upper()

    df, fundamentals, indicators, analysis = _analyse(stock_name)

    # Indicators are already plain floats-or-None (analysis.py converts NaN
    # to None), so no numpy types or NaN can reach the JSON encoder here.
    return {
        "symbol": stock_name,
        "name": get_company_name(stock_name),
        "as_of": df["Date"].max().strftime("%Y-%m-%d"),
        "history_days": int(len(df)),

        # --- Technical indicators ---
        "current_price": indicators["Current Price"],
        "ma20": indicators["MA20"],
        "ma50": indicators["MA50"],
        "rsi": indicators["RSI"],
        "macd": indicators["MACD"],
        "macd_signal": indicators["MACD Signal"],
        "macd_trend": indicators["MACD Trend"],
        "trend": indicators["Trend"],

        # --- Fundamentals (plain Python types straight from the JSON file) ---
        "pe_ratio": fundamentals.get("PE Ratio"),
        "eps": fundamentals.get("EPS"),
        "revenue_growth": fundamentals.get("Revenue Growth"),
        "earnings_growth": fundamentals.get("Earnings Growth"),
        "roe": fundamentals.get("ROE"),
        "debt_to_equity": fundamentals.get("Debt to Equity"),
        "dividend_yield": fundamentals.get("Dividend Yield"),
        "sector": fundamentals.get("Sector"),
        "industry": fundamentals.get("Industry"),
        "week_52_high": fundamentals.get("52 Week High"),
        "week_52_low": fundamentals.get("52 Week Low"),

        # Raw market cap in rupees - a different concept from the AMFI
        # category below, which is a 6-month-average-based classification.
        "market_cap": fundamentals.get("Market Cap"),
        "market_cap_category": get_market_cap_category(stock_name),

        # --- Assessments ---
        "technical_assessment": analysis["Technical"]["Assessment"],
        "momentum_assessment": analysis["Momentum"]["Assessment"],
        "valuation_assessment": analysis["Valuation"]["Assessment"],
        "fundamentals_assessment": analysis["Fundamentals"]["Assessment"],
        "price_position_assessment": analysis["Price Position"]["Assessment"],

        # --- Overall rating ---
        "overall_rating": analysis["Overall"]["Label"],
        "overall_score": round(float(analysis["Overall"]["Score"]), 1),
        # How much of the analysis was backed by real data (0-1). The UI
        # warns the user when this is low, so a score built on partial data
        # is never mistaken for a fully-informed one.
        "confidence": analysis["Overall"].get("Confidence"),

        # --- Explanations ---
        "reasons": analysis["Overall"]["Reasons"],
        "warnings": analysis["Warnings"],
    }


# How far back each chart range looks, relative to the newest date in the
# CSV. If history doesn't reach that far back, the filter simply returns
# what exists - it never errors or invents data.
CHART_RANGE_OFFSETS = {
    "1M": pd.DateOffset(months=1),
    "6M": pd.DateOffset(months=6),
    "1Y": pd.DateOffset(years=1),
    "5Y": pd.DateOffset(years=5),
}


@app.get("/api/stocks/{stock_name}/chart")
def get_stock_chart(stock_name: str):
    stock_name = stock_name.strip().upper()

    try:
        df = load_price_history(stock_name)
    except FileNotFoundError as error:
        raise HTTPException(
            status_code=404, detail=f"No price data found for '{stock_name}'."
        ) from error
    except DataFileError as error:
        raise HTTPException(
            status_code=422,
            detail=f"Price data for '{stock_name}' could not be read: {error}",
        ) from error

    # Reuses the existing indicator logic rather than recomputing rolling
    # averages here. It adds MA20/MA50 columns to df in place.
    calculate_indicators(df)

    latest_date = df["Date"].max()

    def points_for_range(range_key):
        cutoff = latest_date - CHART_RANGE_OFFSETS[range_key]
        subset = df[df["Date"] >= cutoff]

        points = []
        for row in subset.itertuples(index=False):
            # MA20/MA50 are NaN for the first 19/49 rows (not enough prior
            # days for a full window). NaN is not valid JSON, so it becomes
            # null and Recharts simply leaves a gap in the line.
            points.append(
                {
                    "date": row.Date.strftime("%Y-%m-%d"),
                    "price": round(float(row.Close), 2),
                    "dma20": None if pd.isna(row.MA20) else round(float(row.MA20), 2),
                    "dma50": None if pd.isna(row.MA50) else round(float(row.MA50), 2),
                }
            )
        return points

    return {range_key: points_for_range(range_key) for range_key in CHART_RANGE_OFFSETS}


@app.get("/api/stocks/{stock_name}/peers")
def get_stock_peers(stock_name: str):
    """
    Sector peers for a stock, with the comparison metrics already computed.

    This exists so the frontend makes ONE request instead of N+1 (previously
    it fetched the full stock list, then a full analysis for every sector
    peer - about 4 extra round trips per stock, and far worse in a big
    sector). All the data needed here is already in the cached list, so no
    indicator work runs at all.
    """
    stock_name = stock_name.strip().upper()

    stocks = get_stock_list()
    target = next((entry for entry in stocks if entry["symbol"] == stock_name), None)

    if target is None:
        raise HTTPException(status_code=404, detail=f"'{stock_name}' is not available.")

    sector = target.get("sector")
    if not sector:
        # Not an error: a stock with no sector genuinely has no peer group.
        return {"sector": None, "peers": [], "sector_average": None}

    peers = []
    for entry in stocks:
        if entry.get("sector") != sector:
            continue

        try:
            fundamentals = load_fundamentals(entry["symbol"])
        except (FileNotFoundError, DataFileError):
            continue

        roe = fundamentals.get("ROE")
        revenue_growth = fundamentals.get("Revenue Growth")
        earnings_growth = fundamentals.get("Earnings Growth")

        peers.append(
            {
                "symbol": entry["symbol"],
                "name": entry["name"],
                "price": entry.get("current_price"),
                "pe": fundamentals.get("PE Ratio"),
                # Stored as fractions (0.139); the UI shows whole percents.
                # Converting here keeps that rule in one place server-side.
                "roe": round(roe * 100, 2) if roe is not None else None,
                "debt_equity": fundamentals.get("Debt to Equity"),
                "revenue_growth": (
                    round(revenue_growth * 100, 2) if revenue_growth is not None else None
                ),
                "earnings_growth": (
                    round(earnings_growth * 100, 2) if earnings_growth is not None else None
                ),
                "dividend_yield": fundamentals.get("Dividend Yield"),
            }
        )

    def average(key):
        values = [peer[key] for peer in peers if peer.get(key) is not None]
        if not values:
            return None
        return round(sum(values) / len(values), 2)

    return {
        "sector": sector,
        "peers": sorted(peers, key=lambda peer: peer["symbol"]),
        "sector_average": {"pe": average("pe"), "roe": average("roe")},
    }
