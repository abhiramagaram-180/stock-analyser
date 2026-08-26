"""
manage_stocks.py - CLI for managing which stocks this backend can serve.

Usage:
    python manage_stocks.py add SYMBOL [SYMBOL ...]
    python manage_stocks.py update SYMBOL [SYMBOL ...]
    python manage_stocks.py update-all
    python manage_stocks.py list

`add` and `update` do the same thing under the hood (fetch price history +
fundamentals, overwriting whatever's there) - `add` is just the friendlier
name for "this symbol doesn't exist yet".

This script touches NO application code. Once data/{SYMBOL}.csv and
data/{SYMBOL}_info.json exist, the backend's directory-based discovery
picks the stock up on the next request. Adding a stock never requires a
code change.
"""

import argparse
import sys

from company_data import fetch_company_info
from config import MARKET_DATA_PROVIDER
from fetch_data import fetch_price_history
from providers import (
    ProviderNotConfigured,
    get_fundamentals_provider,
    get_market_data_provider,
)
from stock_registry import is_valid_symbol, normalize_symbol
from stock_store import discover_symbols, has_fundamentals, has_price_history


def process_symbol(symbol, market_provider, fundamentals_provider):
    """
    Fetches price history and fundamentals for one symbol.

    Never raises - always returns (symbol, success, error_message) so a
    batch keeps going after one symbol fails instead of aborting on the
    first bad ticker.

    The two fetches are independent: if fundamentals fail but prices
    succeeded, that's reported as a failure (the stock won't be servable
    without both files) but the price file is still left in place, so a
    later `update` only has to redo the part that broke.
    """
    symbol = normalize_symbol(symbol)

    if not is_valid_symbol(symbol):
        return symbol, False, "Not a valid NSE symbol."

    try:
        fetch_price_history(symbol, provider=market_provider)
    except Exception as error:
        return symbol, False, f"price history: {error}"

    try:
        fetch_company_info(symbol, provider=fundamentals_provider)
    except Exception as error:
        return symbol, False, f"fundamentals: {error}"

    return symbol, True, None


def run_batch(symbols):
    """
    Processes a list of symbols, printing progress as it goes and a summary
    at the end. Returns True only if every symbol succeeded.
    """
    market_provider = get_market_data_provider()
    fundamentals_provider = get_fundamentals_provider()

    # Fail fast with a clear message if the selected provider can't run,
    # rather than producing the same auth error once per symbol.
    try:
        market_provider.ensure_ready()
    except ProviderNotConfigured as error:
        print(f"Market data provider '{market_provider.name}' is not usable:\n  {error}")
        return False

    print(f"Market data:  {market_provider.display_name}")
    print(f"Fundamentals: {fundamentals_provider.display_name}")
    print(f"Processing {len(symbols)} symbol(s): {', '.join(symbols)}\n")

    results = []
    for index, symbol in enumerate(symbols, start=1):
        # Progress matters here: a bulk update over hundreds of stocks is
        # rate-limited and slow, and silence looks like a hang.
        print(f"  [{index}/{len(symbols)}] {symbol} ... ", end="", flush=True)
        result = process_symbol(symbol, market_provider, fundamentals_provider)
        print("OK" if result[1] else f"FAILED - {result[2]}")
        results.append(result)

    succeeded = [r for r in results if r[1]]
    failed = [r for r in results if not r[1]]

    print(f"\n{len(succeeded)}/{len(results)} succeeded.")
    if failed:
        print(f"Failed: {', '.join(symbol for symbol, _, _ in failed)}")

    return not failed


def command_list():
    """Prints every discovered stock and flags incomplete ones."""
    symbols = discover_symbols()

    if not symbols:
        print("No stocks in data/ yet. Add one with: python manage_stocks.py add TCS")
        return True

    print(f"{len(symbols)} stock(s) in data/:\n")
    incomplete = []
    for symbol in symbols:
        has_info = has_fundamentals(symbol)
        status = "" if has_info else "  <-- missing fundamentals, not servable"
        if not has_info:
            incomplete.append(symbol)
        print(f"  {symbol}{status}")

    if incomplete:
        print(
            f"\n{len(incomplete)} stock(s) incomplete. Fix with: "
            f"python manage_stocks.py update {' '.join(incomplete)}"
        )

    return True


def main():
    parser = argparse.ArgumentParser(
        description="Add or update the stock data files this backend serves.",
    )
    parser.add_argument(
        "--provider",
        help=(
            "Override the market-data provider for this run "
            f"(default: {MARKET_DATA_PROVIDER}). Fundamentals always come from yfinance."
        ),
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    add_parser = subparsers.add_parser("add", help="Add one or more new stocks.")
    add_parser.add_argument("symbols", nargs="+", help="Stock symbols, e.g. WIPRO")

    update_parser = subparsers.add_parser("update", help="Re-fetch one or more existing stocks.")
    update_parser.add_argument("symbols", nargs="+", help="Stock symbols, e.g. TCS")

    subparsers.add_parser("update-all", help="Re-fetch every stock currently in data/.")
    subparsers.add_parser("list", help="Show every stock currently in data/.")

    args = parser.parse_args()

    if args.provider:
        # Applied before any provider is constructed, so the override is
        # picked up by the normal config path rather than a special case.
        import os

        os.environ["MARKET_DATA_PROVIDER"] = args.provider
        import config

        config.MARKET_DATA_PROVIDER = args.provider.strip().lower()

    if args.command == "list":
        sys.exit(0 if command_list() else 1)

    if args.command in ("add", "update"):
        symbols = [normalize_symbol(symbol) for symbol in args.symbols]
    else:  # update-all
        symbols = discover_symbols()
        if not symbols:
            print("No existing stocks found in data/ - nothing to update.")
            sys.exit(0)

    # Warn (don't fail) when `add` targets something that already exists -
    # it's a legitimate way to force a refresh, but worth surfacing in case
    # the wrong subcommand was used.
    if args.command == "add":
        existing = [symbol for symbol in symbols if has_price_history(symbol)]
        if existing:
            print(f"Note: already present, will be refreshed: {', '.join(existing)}\n")

    sys.exit(0 if run_batch(symbols) else 1)


if __name__ == "__main__":
    main()
