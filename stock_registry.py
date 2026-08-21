"""
stock_registry.py

Small shared module so fetch_data.py, company_data.py, and
manage_stocks.py all agree on two things, in exactly one place each:

1. resolve_ticker(symbol) - how to turn OUR symbol (e.g. "TCS") into the
   ticker yfinance expects (e.g. "TCS.NS").
2. discover_known_symbols() - which stocks we currently track, based on
   what's actually in data/ - the same principle api/main.py already
   uses to decide which stocks the backend can serve. No hardcoded
   stock list lives here or anywhere else in the acquisition pipeline.
"""

from pathlib import Path

# NSE tickers are almost always just "{SYMBOL}.NS" - true for all of
# RELIANCE.NS, TCS.NS, INFY.NS, HDFCBANK.NS. This override table exists
# only for the exceptions (renamed companies, unusual series suffixes,
# etc.) - add an entry here ONLY when the plain ".NS" convention is
# actually wrong for a specific symbol. This is deliberately not a
# growing list of every stock we track - just the exceptions to a rule.
TICKER_OVERRIDES = {}


def resolve_ticker(symbol):
    """
    Returns the yfinance ticker for a stock symbol. Checks the override
    table first, then falls back to the "{SYMBOL}.NS" convention that
    covers the overwhelming majority of NSE-listed stocks.
    """
    symbol = symbol.upper()
    return TICKER_OVERRIDES.get(symbol, f"{symbol}.NS")


def discover_known_symbols():
    """
    Returns the sorted list of stock symbols we currently have price
    history for (data/{SYMBOL}.csv), used for "update everything we
    already track" operations. This mirrors api/main.py's own discovery
    logic - deliberately not a separate hardcoded list that could drift
    out of sync with what the backend actually serves.
    """
    return sorted(path.stem.upper() for path in Path("data").glob("*.csv"))
