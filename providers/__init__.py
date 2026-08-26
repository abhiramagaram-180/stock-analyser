"""
providers - market data and fundamentals sources, behind stable interfaces.

The rest of the application asks for a provider here and never imports a
concrete implementation directly. That's what makes the eventual
yfinance -> Zerodha switch a one-line config change:

    MARKET_DATA_PROVIDER=zerodha

Fundamentals are resolved separately (get_fundamentals_provider) and stay
on yfinance regardless, because Kite Connect has no fundamentals data.
"""

from config import MARKET_DATA_PROVIDER

from .base import (
    FundamentalsProvider,
    MarketDataProvider,
    ProviderError,
    ProviderNotConfigured,
    SymbolNotFound,
)
from .yfinance_provider import YFinanceFundamentalsProvider, YFinanceProvider

# Registry of available market-data providers. Adding a third one (say a
# broker or a CSV importer) means writing the class and adding it here -
# no changes anywhere else in the app.
_MARKET_DATA_PROVIDERS = {}


def _register_market_data_providers():
    _MARKET_DATA_PROVIDERS["yfinance"] = YFinanceProvider

    # Imported lazily so a missing/broken optional dependency can never stop
    # the default yfinance path from working.
    try:
        from .zerodha_provider import ZerodhaProvider

        _MARKET_DATA_PROVIDERS["zerodha"] = ZerodhaProvider
    except ImportError:  # pragma: no cover
        pass


_register_market_data_providers()


def available_market_data_providers():
    """Names of every provider that can be selected via config."""
    return sorted(_MARKET_DATA_PROVIDERS)


def get_market_data_provider(name=None):
    """
    Returns the configured MarketDataProvider instance.

    Never raises just because a provider is unconfigured - construction is
    always safe. Call `.ensure_ready()` on the result (or `.is_ready()`) to
    find out whether it can actually serve data.
    """
    name = (name or MARKET_DATA_PROVIDER).strip().lower()

    provider_class = _MARKET_DATA_PROVIDERS.get(name)
    if provider_class is None:
        raise ProviderNotConfigured(
            f"Unknown market data provider '{name}'. "
            f"Available: {', '.join(available_market_data_providers())}."
        )

    return provider_class()


def get_fundamentals_provider():
    """
    Returns the fundamentals provider.

    Deliberately NOT configurable: yfinance is the only source we have for
    fundamentals, and Zerodha will never be one (see providers/base.py).
    Hardcoding it here is honest - a config option implying a choice that
    doesn't exist would be worse.
    """
    return YFinanceFundamentalsProvider()


__all__ = [
    "FundamentalsProvider",
    "MarketDataProvider",
    "ProviderError",
    "ProviderNotConfigured",
    "SymbolNotFound",
    "available_market_data_providers",
    "get_fundamentals_provider",
    "get_market_data_provider",
]
