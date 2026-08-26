"""
providers/yfinance_provider.py - the currently ACTIVE market-data provider.

This is the same download/flatten logic the project has always used, moved
behind the MarketDataProvider interface so it can be swapped for Zerodha
later without touching the analysis engine.

It needs no credentials, which is exactly why it stays the default: a fresh
clone runs immediately.

This file also provides the fundamentals implementation. Unlike the price
side, fundamentals are expected to STAY on yfinance permanently - Zerodha's
Kite Connect has no fundamentals endpoint (see providers/base.py).
"""

import pandas as pd
import yfinance as yf

from .base import (
    PRICE_HISTORY_COLUMNS,
    FundamentalsProvider,
    MarketDataProvider,
    ProviderError,
    SymbolNotFound,
)

# NSE tickers on Yahoo Finance are almost always "{SYMBOL}.NS" - true for
# RELIANCE.NS, TCS.NS, INFY.NS, HDFCBANK.NS and every stock we currently
# track. This table exists ONLY for exceptions (renamed companies, unusual
# series suffixes). Add an entry only when the plain ".NS" convention is
# genuinely wrong for a symbol - it is not meant to grow into a list of
# every stock in the universe.
#
# Note this mapping is yfinance-specific: Zerodha addresses the same stocks
# as "NSE:TCS", so its own naming lives in zerodha_provider.py.
TICKER_OVERRIDES = {}


def resolve_ticker(symbol):
    """Our symbol (e.g. "TCS") -> the ticker yfinance expects ("TCS.NS")."""
    symbol = symbol.upper()
    return TICKER_OVERRIDES.get(symbol, f"{symbol}.NS")


class YFinanceProvider(MarketDataProvider):
    """Daily price history from Yahoo Finance. No credentials required."""

    name = "yfinance"
    display_name = "Yahoo Finance (yfinance)"

    def get_price_history(self, symbol, days):
        ticker = resolve_ticker(symbol)

        # yfinance takes a period string rather than a day count. Round up
        # to the nearest period it supports so we never fetch LESS than the
        # caller asked for.
        if days <= 30:
            period = "1mo"
        elif days <= 90:
            period = "3mo"
        elif days <= 180:
            period = "6mo"
        elif days <= 365:
            period = "1y"
        elif days <= 730:
            period = "2y"
        else:
            period = "5y"

        try:
            df = yf.download(
                ticker,
                period=period,
                auto_adjust=True,
                progress=False,
            )
        except Exception as error:
            # Network failures, HTTP errors, unexpected response shapes -
            # normalise them all into our own exception type so callers
            # don't have to know yfinance's internals.
            raise ProviderError(f"yfinance request failed for '{ticker}': {error}") from error

        if df is None or df.empty:
            raise SymbolNotFound(f"yfinance returned no price data for '{ticker}'.")

        # yfinance returns MultiIndex columns ("Close", "TCS.NS") when a
        # ticker is passed; flatten to just the field name.
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.droplevel(1)

        # Date is the index - make it a normal column.
        df = df.reset_index()

        missing = [column for column in PRICE_HISTORY_COLUMNS if column not in df.columns]
        if missing:
            raise ProviderError(
                f"yfinance response for '{ticker}' is missing columns: {', '.join(missing)}"
            )

        return df[PRICE_HISTORY_COLUMNS]


class YFinanceFundamentalsProvider(FundamentalsProvider):
    """
    Company fundamentals from Yahoo Finance.

    This stays on yfinance even once Zerodha becomes the price provider,
    because Kite Connect does not serve fundamentals at all.
    """

    name = "yfinance"
    display_name = "Yahoo Finance (yfinance)"

    def get_fundamentals(self, symbol):
        symbol = symbol.upper()
        ticker = resolve_ticker(symbol)

        try:
            info = yf.Ticker(ticker).info
        except Exception as error:
            raise ProviderError(
                f"yfinance fundamentals request failed for '{ticker}': {error}"
            ) from error

        if not info:
            raise SymbolNotFound(f"yfinance returned no company info for '{ticker}'.")

        # `.get()` throughout: yfinance omits keys entirely for fields it
        # doesn't have, and a missing fundamental must degrade to None
        # rather than raising - the scoring engine already handles None.
        return {
            "Company": symbol,
            "Current Price": info.get("currentPrice"),
            "PE Ratio": info.get("trailingPE"),
            "EPS": info.get("trailingEps"),
            "Revenue Growth": info.get("revenueGrowth"),
            "Earnings Growth": info.get("earningsGrowth"),
            "ROE": info.get("returnOnEquity"),
            "Debt to Equity": info.get("debtToEquity"),
            "Market Cap": info.get("marketCap"),
            "Dividend Yield": info.get("dividendYield"),
            "Sector": info.get("sector"),
            "Industry": info.get("industry"),
            "52 Week High": info.get("fiftyTwoWeekHigh"),
            "52 Week Low": info.get("fiftyTwoWeekLow"),
        }
