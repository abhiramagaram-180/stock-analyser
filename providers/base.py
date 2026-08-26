"""
providers/base.py - the contract every market-data provider must satisfy.

WHY THIS EXISTS
---------------
The analysis engine (analysis.py, scoring.py) should never know or care
where price data came from. It reads a DataFrame of daily candles and
computes indicators. That's it.

So everything provider-specific - yfinance's "TCS.NS" ticker convention,
Zerodha's numeric instrument tokens, each one's auth and rate limits -
lives behind this interface. Swapping providers is then a config change
(MARKET_DATA_PROVIDER=zerodha), not a rewrite.

WHAT IS *NOT* HERE
------------------
Fundamentals (P/E, EPS, ROE, sector, market cap) are deliberately NOT part
of MarketDataProvider. Zerodha's Kite Connect is a *trading* API - it
serves prices, candles and order execution, and does not publish company
fundamentals at all. Pretending otherwise would mean designing an
interface that one of our two providers can never implement.

Fundamentals therefore have their own separate interface
(FundamentalsProvider, below), which is expected to stay on yfinance even
after Zerodha becomes the price provider. See README.md.
"""

from abc import ABC, abstractmethod


class ProviderError(Exception):
    """Base class for provider failures - lets callers catch provider
    problems specifically instead of a bare `Exception`."""


class ProviderNotConfigured(ProviderError):
    """
    Raised when a provider is selected but can't run because credentials or
    dependencies are missing (e.g. MARKET_DATA_PROVIDER=zerodha with no API
    key set). Separate from ProviderError so startup/config problems can be
    reported differently from a mid-run network failure.
    """


class SymbolNotFound(ProviderError):
    """Raised when the provider has no data for the requested symbol."""


# Column names every provider must return, in this order. The analysis
# engine relies on these exact names, so normalising to them is each
# provider's job - not the caller's.
PRICE_HISTORY_COLUMNS = ["Date", "Open", "High", "Low", "Close", "Volume"]


class MarketDataProvider(ABC):
    """
    Supplies price data - and nothing else.

    Implementations must be safe to construct even when they can't actually
    serve data; raise ProviderNotConfigured from `ensure_ready()` instead of
    from `__init__`, so that simply importing or listing providers never
    explodes on a machine without credentials.
    """

    #: Short lowercase identifier used in config and logs, e.g. "yfinance".
    name = "base"

    #: Human-readable label shown in the UI / API metadata.
    display_name = "Base provider"

    def ensure_ready(self):
        """
        Raise ProviderNotConfigured if this provider can't serve requests.
        Default implementation assumes no configuration is needed.
        """
        return None

    def is_ready(self):
        """Convenience wrapper - True if ensure_ready() passes."""
        try:
            self.ensure_ready()
            return True
        except ProviderNotConfigured:
            return False

    @abstractmethod
    def get_price_history(self, symbol, days):
        """
        Return a pandas DataFrame of daily candles for `symbol`, covering
        roughly the last `days` calendar days.

        Must return exactly the PRICE_HISTORY_COLUMNS above, sorted oldest
        first, with `Date` as datetimes and the rest numeric.

        Raise SymbolNotFound if the provider has no data for the symbol.
        """
        raise NotImplementedError


class FundamentalsProvider(ABC):
    """
    Supplies company fundamentals - P/E, EPS, ROE, sector, market cap, etc.

    Kept deliberately separate from MarketDataProvider because the two have
    genuinely different sources: prices will move to Zerodha, fundamentals
    cannot (Kite Connect does not expose them).
    """

    name = "base"
    display_name = "Base fundamentals provider"

    def ensure_ready(self):
        return None

    @abstractmethod
    def get_fundamentals(self, symbol):
        """
        Return a dict of company fundamentals for `symbol`, using the field
        names the rest of the app expects (see storage.FUNDAMENTAL_FIELDS).
        Missing values should be None rather than omitted.
        """
        raise NotImplementedError
