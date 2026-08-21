"""
manage_stocks.py - thin CLI for adding/updating the stocks this backend
can serve.

Usage:
    python manage_stocks.py add SYMBOL [SYMBOL ...]
    python manage_stocks.py update SYMBOL [SYMBOL ...]
    python manage_stocks.py update-all

`add` and `update` do the exact same thing under the hood (fetch price
history + fetch fundamentals, overwriting whatever's already there) -
`add` is just the friendlier name for "this symbol doesn't exist yet".

This script does NOT touch api/main.py, analysis.py, scoring.py, or the
frontend - none of them need to know or care how a stock's data files
came to exist. Once data/{SYMBOL}.csv + data/{SYMBOL}_info.json exist,
the existing discovery-based architecture (GET /api/stocks scanning
data/) picks the stock up automatically on the next request.
"""

import argparse
import sys

from stock_registry import resolve_ticker, discover_known_symbols
from fetch_data import fetch_price_history
from company_data import fetch_company_info


def process_symbol(symbol):
    """
    Fetches both price history and fundamentals for one symbol.

    Never raises - always returns (symbol, success, error_message) so
    callers can keep processing the rest of a batch after one symbol
    fails, instead of the whole run aborting on the first bad ticker.
    """
    symbol = symbol.upper()
    ticker = resolve_ticker(symbol)

    try:
        fetch_price_history(symbol, ticker)
        fetch_company_info(symbol, ticker)
        return symbol, True, None
    except Exception as error:
        # Deliberately broad: yfinance/network failures surface as
        # several different exception types (HTTP errors, ValueError for
        # empty data, unexpected response shapes, etc.) - a single bad
        # symbol must never crash a multi-symbol batch.
        return symbol, False, str(error)


def run_batch(symbols):
    """Processes a list of symbols, printing a per-symbol result and a
    final summary. Returns True only if every symbol succeeded."""
    results = [process_symbol(symbol) for symbol in symbols]

    print()
    for symbol, ok, error in results:
        status = "OK" if ok else f"FAILED - {error}"
        print(f"  {symbol}: {status}")

    succeeded = [r for r in results if r[1]]
    failed = [r for r in results if not r[1]]

    print(f"\n{len(succeeded)}/{len(results)} succeeded.")
    if failed:
        print(f"Failed: {', '.join(symbol for symbol, _, _ in failed)}")

    return len(failed) == 0


def main():
    parser = argparse.ArgumentParser(
        description="Add or update the stock data files this backend serves."
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    add_parser = subparsers.add_parser("add", help="Add one or more new stocks.")
    add_parser.add_argument("symbols", nargs="+", help="Stock symbols, e.g. WIPRO")

    update_parser = subparsers.add_parser("update", help="Re-fetch one or more existing stocks.")
    update_parser.add_argument("symbols", nargs="+", help="Stock symbols, e.g. TCS")

    subparsers.add_parser("update-all", help="Re-fetch every stock currently in data/.")

    args = parser.parse_args()

    if args.command in ("add", "update"):
        symbols = args.symbols
    else:  # update-all
        symbols = discover_known_symbols()
        if not symbols:
            print("No existing stocks found in data/ - nothing to update.")
            sys.exit(0)

    print(f"Processing {len(symbols)} symbol(s): {', '.join(s.upper() for s in symbols)}")
    success = run_batch(symbols)

    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
