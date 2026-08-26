"""
stock_registry.py - symbol helpers shared across the acquisition pipeline.

This module used to own two things: yfinance ticker resolution and stock
discovery. Both have since moved to where they belong:

  * Ticker resolution is provider-specific (yfinance wants "TCS.NS",
    Zerodha wants instrument token 2953217), so it now lives inside each
    provider - see providers/yfinance_provider.py.
  * Discovery is a storage concern, so it now lives in stock_store.py.

What remains here is symbol normalisation plus re-exports, so existing
imports and scripts keep working and there's still one obvious place to
look up "what does the app consider a valid symbol".
"""

from providers.yfinance_provider import TICKER_OVERRIDES, resolve_ticker
from stock_store import discover_symbols


def normalize_symbol(symbol):
    """
    Canonical form of a user-supplied symbol: uppercase, no surrounding
    whitespace. Everything that stores or looks up a symbol should run it
    through here first so "tcs", " TCS " and "TCS" are the same stock.
    """
    return (symbol or "").strip().upper()


def is_valid_symbol(symbol):
    """
    Cheap sanity check before hitting the network or touching the filesystem.

    Deliberately permissive - NSE symbols include digits, ampersands and
    hyphens (M&M, BAJAJ-AUTO, 3MINDIA) - it only rejects input that would be
    unsafe or meaningless as a filename component.
    """
    symbol = normalize_symbol(symbol)
    if not symbol or len(symbol) > 30:
        return False
    return all(character.isalnum() or character in "&-_." for character in symbol)


# Backwards-compatible aliases. discover_known_symbols() was this module's
# original name for what is now stock_store.discover_symbols().
discover_known_symbols = discover_symbols

__all__ = [
    "TICKER_OVERRIDES",
    "discover_known_symbols",
    "discover_symbols",
    "is_valid_symbol",
    "normalize_symbol",
    "resolve_ticker",
]
