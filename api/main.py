import json
import pandas as pd
from pathlib import Path
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

# We reuse the existing functions instead of rewriting any analysis or
# scoring logic. calculate_indicators() and analyze_stock() do all the
# real work - this file's job is just to expose them over HTTP.
from analysis import load_company_data, load_stock_data, calculate_indicators
from scoring import analyze_stock

app = FastAPI()

# ----------------------------------------------------------------------------
# Market-cap classification (Large/Mid/Small Cap)
# ----------------------------------------------------------------------------
# Loaded ONCE at import time, not per-request - this file has ~2,300
# entries (one per NSE-listed company in AMFI's dataset that actually has
# an NSE symbol), so re-reading it on every request would be wasteful.
#
# This is a lookup TABLE, not our stock universe: it maps any NSE symbol
# AMFI classified to a category. Our app's actual stock universe is still
# whatever has a data/{SYMBOL}.csv + data/{SYMBOL}_info.json pair - see
# list_stocks() below. A stock existing in this classification file does
# NOT make it appear in /api/stocks.
#
# Source: AMFI's "Average Market Capitalization of listed companies"
# circular (SEBI Oct 6, 2017 categorization), converted from the official
# .xlsx into this JSON once, offline - see the conversion notes in the
# project README/commit for how to regenerate it if AMFI publishes an
# updated list later.
MARKET_CAP_CLASSIFICATION_PATH = Path(__file__).parent / "market_cap_classification.json"

with open(MARKET_CAP_CLASSIFICATION_PATH, "r") as f:
    MARKET_CAP_CLASSIFICATION = json.load(f)


def get_market_cap_category(symbol):
    """
    Looks up a stock's Large/Mid/Small Cap classification by NSE symbol.
    Returns None (not a made-up category) if the symbol isn't in AMFI's
    dataset - e.g. a newly-added stock that hasn't been classified yet,
    or one that's BSE-only.
    """
    entry = MARKET_CAP_CLASSIFICATION.get(symbol.upper())
    return entry["market_cap_category"] if entry else None


def get_company_name(symbol):
    """
    Resolves a display name for a stock symbol. Preferred source is the
    AMFI classification data - it already has a real company name for
    ~2,300 NSE symbols (e.g. "Tata Consultancy Services Ltd."), so no
    separate hardcoded mapping is needed. Falls back to the bare symbol
    if it isn't in AMFI's dataset (company_data.py's own JSON only saves
    "Company": "TCS" - the symbol itself - so it has nothing better to
    offer as a fallback). Matches strictly by symbol, same as
    get_market_cap_category() - no fuzzy/name-based matching.
    """
    entry = MARKET_CAP_CLASSIFICATION.get(symbol.upper())
    if entry and entry.get("name"):
        return entry["name"]
    return symbol

# Allow the React dev server (running on Vite's default port, 5173) to
# call this API from the browser. Without this, the browser blocks the
# request due to the same-origin policy, and you'd see a CORS error in
# the browser console instead of a response.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/hello")
def hello():
    return {"message": "Hello from Stock Analyser API"}


def get_latest_close_price(symbol):
    """
    Returns just the most recent closing price for a symbol - NOT the
    full analysis. This calls load_stock_data() (parses the CSV, same as
    the full pipeline needs to) but stops there: no calculate_indicators()
    (no rolling means, RSI, MACD) and no analyze_stock() (no scoring).
    That's the whole point - list_stocks() needs to do this for every
    discovered stock, and must stay cheap even as the stock count grows
    into the thousands, so only the one cheap value (latest Close) is
    computed here.
    Returns None if the CSV is missing or can't be parsed - callers
    should treat that as "price unavailable", not a hard error, since
    the rest of a stock's listing (name, sector, category) can still be
    shown without it.
    """
    try:
        df = load_stock_data(symbol)
    except FileNotFoundError:
        return None
    if df.empty:
        return None
    try:
        return round(float(df.iloc[-1]["Close"]), 2)
    except (KeyError, ValueError, TypeError):
        return None


@app.get("/api/stocks")
def list_stocks():
    # ----------------------------------------------------------------------
    # Dynamic stock discovery
    # ----------------------------------------------------------------------
    # The data/{SYMBOL}.csv + data/{SYMBOL}_info.json pair is the ONLY
    # source of truth for which stocks this backend can serve - not a
    # hardcoded symbol list, and not AMFI's classification data (which is
    # used only to look up a category/name for a symbol we already know
    # about, never to decide whether that symbol exists here).
    #
    # This means dropping a new CSV+JSON pair into data/ makes that stock
    # appear here automatically, with zero code changes anywhere.
    available = []

    for csv_path in sorted(Path("data").glob("*.csv")):
        symbol = csv_path.stem.upper()

        # A CSV alone isn't a complete pair - confirm the matching
        # info.json exists (and is valid) too. Reuses load_company_data()
        # rather than duplicating file-reading logic.
        try:
            company_data = load_company_data(symbol)
        except FileNotFoundError:
            # CSV exists but no matching *_info.json - incomplete pair,
            # skip it rather than serving a half-populated entry.
            continue
        except json.JSONDecodeError:
            # info.json exists but isn't valid JSON - skip rather than
            # letting one malformed file break the whole endpoint.
            continue

        entry = {
            "symbol": symbol,
            "name": get_company_name(symbol),
            "sector": company_data.get("Sector"),
            "market_cap": company_data.get("Market Cap"),
            "market_cap_category": get_market_cap_category(symbol),
        }

        # current_price is cheap (see get_latest_close_price above) so we
        # include it. rating/score are deliberately NOT included here -
        # they're the literal output of the full technical + scoring
        # pipeline (calculate_indicators + all four assess_* functions +
        # calculate_overall_score), and running that for every discovered
        # stock on every list request is exactly what this endpoint must
        # avoid as the stock count grows. Get those from
        # GET /api/stocks/{symbol} instead, one stock at a time.
        #
        # Only set the key when we actually have a number - never set it
        # to None/null, since the frontend's StockCard treats "key absent"
        # (undefined) as "don't show this", but would crash calling
        # .toFixed() on an explicit null.
        price = get_latest_close_price(symbol)
        if price is not None:
            entry["current_price"] = price

        available.append(entry)

    return available


@app.get("/api/stocks/{stock_name}")
def get_stock_analysis(stock_name: str):
    # Normalize to uppercase so /api/stocks/tcs and /api/stocks/TCS both
    # work, since our CSV/JSON files are named like "TCS.csv".
    stock_name = stock_name.upper()

    # Step 1: load the price history CSV for this stock.
    # If the file doesn't exist, load_stock_data's pd.read_csv() raises
    # FileNotFoundError - we catch it and turn it into a proper HTTP 404
    # instead of letting the server crash with a 500 error.
    try:
        df = load_stock_data(stock_name)
    except FileNotFoundError:
        raise HTTPException(
            status_code=404,
            detail=f"No price data found for '{stock_name}'.",
        )

    # Step 2: load the company fundamentals JSON for this stock.
    try:
        company_data = load_company_data(stock_name)
    except FileNotFoundError:
        raise HTTPException(
            status_code=404,
            detail=f"No company data found for '{stock_name}'.",
        )
    except json.JSONDecodeError:
        # Consistent with list_stocks(), which silently skips a symbol
        # with malformed JSON rather than crashing the whole list. Here,
        # since the request is for this ONE specific symbol, a silent
        # skip isn't possible - so we return a clean 404 instead of
        # letting the unhandled JSONDecodeError bubble up as a 500.
        raise HTTPException(
            status_code=404,
            detail=f"Company data for '{stock_name}' is malformed and could not be read.",
        )

    # Step 3: run the existing technical indicator + scoring logic.
    indicators = calculate_indicators(df)
    analysis = analyze_stock(indicators, company_data)

    # Step 4: build the JSON response.
    # indicators' numeric values (Current Price, MA20, MA50, RSI, MACD...)
    # come out of pandas as numpy.float64, which FastAPI/JSON can't
    # serialize directly - so we wrap each one in float() to convert it
    # to a plain Python number.
    return {
        "symbol": stock_name,
        # Same name-resolution function /api/stocks uses (AMFI-preferred,
        # symbol fallback) - one source of truth, not duplicated per endpoint.
        "name": get_company_name(stock_name),

        # --- Technical indicators ---
        "current_price": float(indicators["Current Price"]),
        "ma20": float(indicators["MA20"]),
        "ma50": float(indicators["MA50"]),
        "rsi": float(indicators["RSI"]),
        "macd": float(indicators["MACD"]),
        "macd_signal": float(indicators["MACD Signal"]),
        "macd_trend": indicators["MACD Trend"],
        "trend": indicators["Trend"],

        # --- Fundamentals (already plain Python types from the JSON file) ---
        "pe_ratio": company_data.get("PE Ratio"),
        "eps": company_data.get("EPS"),
        "revenue_growth": company_data.get("Revenue Growth"),
        "earnings_growth": company_data.get("Earnings Growth"),
        "roe": company_data.get("ROE"),
        "debt_to_equity": company_data.get("Debt to Equity"),
        "dividend_yield": company_data.get("Dividend Yield"),
        "sector": company_data.get("Sector"),
        "industry": company_data.get("Industry"),
        "week_52_high": company_data.get("52 Week High"),
        "week_52_low": company_data.get("52 Week Low"),
        # Raw market cap in rupees, straight from company_data.py's saved
        # JSON - no classification (Large/Mid/Small Cap) applied here.
        # It's already a plain Python int/float/None from json.load(), so
        # no float()/serialization wrapping is needed like the pandas
        # values above.
        "market_cap": company_data.get("Market Cap"),
        # Large/Mid/Small Cap classification, looked up from AMFI's
        # official dataset by NSE symbol - a DIFFERENT concept from the
        # raw market_cap above (AMFI's own market-cap number, a 6-month
        # average, is intentionally not used here at all - only its
        # category column is). None if this symbol isn't in AMFI's data.
        "market_cap_category": get_market_cap_category(stock_name),

        # --- Assessments from scoring.py ---
        "technical_assessment": analysis["Technical"]["Assessment"],
        "momentum_assessment": analysis["Momentum"]["Assessment"],
        "valuation_assessment": analysis["Valuation"]["Assessment"],
        "fundamentals_assessment": analysis["Fundamentals"]["Assessment"],

        # --- Overall rating ---
        "overall_rating": analysis["Overall"]["Label"],
        "overall_score": round(float(analysis["Overall"]["Score"]), 1),

        # --- Explanations ---
        "reasons": analysis["Overall"]["Reasons"],
        "warnings": analysis["Warnings"],
    }


# How far back each range should look, relative to the most recent date
# in the CSV. If the data doesn't actually go back that far (e.g. we only
# have 1 year of history but someone asks for "5Y"), the filter below just
# naturally returns whatever's available - it won't error or fabricate data.
CHART_RANGE_OFFSETS = {
    "1M": pd.DateOffset(months=1),
    "6M": pd.DateOffset(months=6),
    "1Y": pd.DateOffset(years=1),
    "5Y": pd.DateOffset(years=5),
}


@app.get("/api/stocks/{stock_name}/chart")
def get_stock_chart(stock_name: str):
    stock_name = stock_name.upper()

    try:
        df = load_stock_data(stock_name)
    except FileNotFoundError:
        raise HTTPException(
            status_code=404,
            detail=f"No price data found for '{stock_name}'.",
        )

    # Reuse the EXISTING indicator logic instead of recalculating rolling
    # averages ourselves. calculate_indicators() mutates `df` in place,
    # adding MA20/MA50/RSI/MACD columns for every row (it also returns a
    # summary dict of just the latest row, which we don't need here).
    calculate_indicators(df)

    latest_date = df["Date"].max()

    def points_for_range(range_key):
        cutoff = latest_date - CHART_RANGE_OFFSETS[range_key]
        subset = df[df["Date"] >= cutoff]

        points = []
        for _, row in subset.iterrows():
            points.append({
                "date": row["Date"].strftime("%Y-%m-%d"),
                "price": round(float(row["Close"]), 2),
                # MA20/MA50 are NaN for the first 19/49 rows of the whole
                # dataset (not enough prior days yet for a full rolling
                # window) - convert those to None, since NaN isn't valid JSON.
                "dma20": None if pd.isna(row["MA20"]) else round(float(row["MA20"]), 2),
                "dma50": None if pd.isna(row["MA50"]) else round(float(row["MA50"]), 2),
            })
        return points

    # Shape matches exactly what StockChart.jsx already expects:
    # { "1M": [...], "6M": [...], "1Y": [...], "5Y": [...] }
    return {range_key: points_for_range(range_key) for range_key in CHART_RANGE_OFFSETS}
