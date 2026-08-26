"""
fetch_data.py - saves daily price history for a symbol into data/.

This no longer talks to yfinance directly. It asks the configured
MarketDataProvider for candles and writes whatever comes back, which is
what makes the yfinance -> Zerodha switch a config change rather than an
edit to this file.
"""

from config import HISTORY_DAYS
from providers import get_market_data_provider
from stock_store import discover_symbols, save_price_history


def fetch_price_history(symbol, provider=None, days=None):
    """
    Downloads daily price history for `symbol` and saves it to
    data/{SYMBOL}.csv, replacing any existing file.

    Raises SymbolNotFound / ProviderError (from providers.base) on failure -
    callers are expected to catch per-symbol so one bad ticker never aborts
    a whole batch.
    """
    provider = provider or get_market_data_provider()
    days = days or HISTORY_DAYS

    df = provider.get_price_history(symbol, days)
    return save_price_history(symbol, df)


if __name__ == "__main__":
    # Running this file directly re-downloads price history for every stock
    # already in data/ (discovered from disk, never a hardcoded list). To ADD
    # a new stock, use manage_stocks.py - this script only knows how to
    # fetch, not which new symbols should exist.
    provider = get_market_data_provider()
    symbols = discover_symbols()

    if not symbols:
        print("No existing stocks found in data/ - nothing to download.")

    for symbol in symbols:
        print(f"\nDownloading {symbol}...")
        try:
            path = fetch_price_history(symbol, provider=provider)
            print(f"Saved {path}")
        except Exception as error:
            print(f"FAILED to download {symbol}: {error}")
