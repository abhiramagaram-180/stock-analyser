"""
company_data.py - saves company fundamentals for a symbol into data/.

Fundamentals come from a FundamentalsProvider, which is a SEPARATE
interface from the price provider on purpose: Zerodha's Kite Connect does
not publish fundamentals at all, so this side of the pipeline is expected
to stay on yfinance even after prices move to Zerodha.
"""

from providers import get_fundamentals_provider
from stock_store import discover_symbols, save_fundamentals


def fetch_company_info(symbol, provider=None):
    """
    Fetches fundamentals for `symbol` and saves them to
    data/{SYMBOL}_info.json, replacing any existing file.

    Individual missing fields are stored as null rather than dropped - the
    scoring engine already treats None as "unknown" and simply excludes
    that metric from the score.
    """
    provider = provider or get_fundamentals_provider()

    data = provider.get_fundamentals(symbol)
    return save_fundamentals(symbol, data)


if __name__ == "__main__":
    # Same principle as fetch_data.py: refreshes every stock already in
    # data/, discovered from disk rather than a hardcoded list.
    provider = get_fundamentals_provider()
    symbols = discover_symbols()

    if not symbols:
        print("No existing stocks found in data/ - nothing to fetch.")

    for symbol in symbols:
        print(f"\nFetching data for {symbol}...")
        try:
            path = fetch_company_info(symbol, provider=provider)
            print(f"Saved {path}")
        except Exception as error:
            print(f"FAILED to fetch {symbol}: {error}")
