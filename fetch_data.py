import os
import yfinance as yf

from stock_registry import resolve_ticker, discover_known_symbols


def fetch_price_history(symbol, ticker=None):
    """
    Downloads 1 year of daily price history for `symbol` and saves it to
    data/{symbol}.csv, overwriting any existing file.

    This is the exact same download/flatten/save logic the original
    fetch_data.py script ran in a fixed 4-stock loop - now just
    parameterized so it can be called for ANY symbol, by manage_stocks.py
    or anything else, instead of only running inline for a hardcoded list.

    Raises ValueError if yfinance returns no data (e.g. an invalid
    ticker) - callers are expected to catch this per-symbol rather than
    letting one bad symbol abort a whole batch.
    """
    if ticker is None:
        ticker = resolve_ticker(symbol)

    os.makedirs("data", exist_ok=True)

    df = yf.download(
        ticker,
        period="1y",
        auto_adjust=True,
        progress=False,
    )

    if df.empty:
        raise ValueError(f"yfinance returned no price data for '{ticker}'.")

    # Flatten MultiIndex columns - unchanged from the original script.
    df.columns = df.columns.droplevel(1)

    # Convert Date index into a normal column - unchanged from the original.
    df = df.reset_index()

    filename = f"data/{symbol.upper()}.csv"
    df.to_csv(filename, index=False)

    return filename


if __name__ == "__main__":
    # Running this file directly re-downloads price history for every
    # stock we already track (discovered from data/, not a hardcoded
    # list). To ADD a brand-new stock, use manage_stocks.py instead -
    # this script only knows how to fetch, not which new symbols to add.
    symbols = discover_known_symbols()

    if not symbols:
        print("No existing stocks found in data/ - nothing to download.")

    for symbol in symbols:
        print(f"\nDownloading {symbol}...")
        try:
            fetch_price_history(symbol)
            print(f"Saved data/{symbol}.csv")
        except Exception as error:
            print(f"FAILED to download {symbol}: {error}")
