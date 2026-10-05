"""
Tests for providers/ and stock_registry.py.

Nothing here touches the network. Yahoo and Zerodha are replaced by fakes.

IMPORTANT about the Zerodha tests: they exercise OUR code (configuration
checks, token-expiry logic, converting Kite's response shape into our
DataFrame) against a fake Kite client. They do NOT prove the real Zerodha
API works - that can only be checked with real credentials.
"""

import sys
import types
from datetime import datetime, timedelta, timezone

import pandas as pd
import pytest

import providers
import stock_registry
from providers import base, yfinance_provider
from providers.zerodha_provider import ZerodhaProvider


# ---------------------------------------------------------------------------
# Registry / selection
# ---------------------------------------------------------------------------
class TestRegistry:
    def test_default_provider_is_yfinance(self):
        assert isinstance(providers.get_market_data_provider("yfinance"), base.MarketDataProvider)
        assert providers.get_market_data_provider("yfinance").name == "yfinance"

    def test_both_providers_are_registered(self):
        assert providers.available_market_data_providers() == ["yfinance", "zerodha"]

    def test_name_is_case_and_whitespace_insensitive(self):
        assert providers.get_market_data_provider("  YFinance ").name == "yfinance"

    def test_unknown_provider_lists_the_valid_choices(self):
        with pytest.raises(base.ProviderNotConfigured) as error:
            providers.get_market_data_provider("bloomberg")
        assert "yfinance" in str(error.value)

    def test_constructing_zerodha_never_needs_credentials(self):
        # Constructing must be safe on a machine with no Zerodha access, or
        # merely LISTING providers would crash the app.
        assert providers.get_market_data_provider("zerodha").name == "zerodha"

    def test_fundamentals_provider_is_yfinance(self):
        assert providers.get_fundamentals_provider().name == "yfinance"

    def test_market_data_provider_is_not_a_fundamentals_provider(self):
        # The two interfaces are deliberately separate (Kite has no fundamentals).
        assert not isinstance(providers.get_market_data_provider("zerodha"), base.FundamentalsProvider)


# ---------------------------------------------------------------------------
# yfinance provider (network faked)
# ---------------------------------------------------------------------------
def fake_yahoo_frame(rows=5):
    """Shaped like a real yf.download result: DatetimeIndex + MultiIndex columns."""
    index = pd.bdate_range("2026-08-01", periods=rows, name="Date")
    columns = pd.MultiIndex.from_product(
        [["Close", "High", "Low", "Open", "Volume"], ["TCS.NS"]]
    )
    frame = pd.DataFrame(1.0, index=index, columns=columns)
    frame[("Volume", "TCS.NS")] = 1000
    return frame


class TestResolveTicker:
    @pytest.mark.parametrize(("symbol", "ticker"), [("TCS", "TCS.NS"), ("tcs", "TCS.NS"), ("M&M", "M&M.NS")])
    def test_default_convention(self, symbol, ticker):
        assert yfinance_provider.resolve_ticker(symbol) == ticker

    def test_overrides_win(self, monkeypatch):
        monkeypatch.setitem(yfinance_provider.TICKER_OVERRIDES, "HPCL", "HINDPETRO.NS")
        assert yfinance_provider.resolve_ticker("hpcl") == "HINDPETRO.NS"


class TestYFinanceProvider:
    def test_flattens_columns_and_returns_the_standard_schema(self, monkeypatch):
        monkeypatch.setattr(yfinance_provider.yf, "download", lambda *a, **k: fake_yahoo_frame())
        df = yfinance_provider.YFinanceProvider().get_price_history("TCS", 30)
        assert list(df.columns) == base.PRICE_HISTORY_COLUMNS
        assert len(df) == 5

    def test_empty_result_means_symbol_not_found(self, monkeypatch):
        monkeypatch.setattr(yfinance_provider.yf, "download", lambda *a, **k: pd.DataFrame())
        with pytest.raises(base.SymbolNotFound):
            yfinance_provider.YFinanceProvider().get_price_history("NOPE", 30)

    def test_library_errors_become_provider_errors(self, monkeypatch):
        def boom(*args, **kwargs):
            raise ConnectionError("network down")

        monkeypatch.setattr(yfinance_provider.yf, "download", boom)
        with pytest.raises(base.ProviderError) as error:
            yfinance_provider.YFinanceProvider().get_price_history("TCS", 30)
        assert "network down" in str(error.value)

    def test_missing_columns_are_reported(self, monkeypatch):
        broken = fake_yahoo_frame().drop(columns=[("Volume", "TCS.NS")])
        monkeypatch.setattr(yfinance_provider.yf, "download", lambda *a, **k: broken)
        with pytest.raises(base.ProviderError) as error:
            yfinance_provider.YFinanceProvider().get_price_history("TCS", 30)
        assert "Volume" in str(error.value)

    @pytest.mark.parametrize(
        ("days", "period"),
        [(10, "1mo"), (30, "1mo"), (31, "3mo"), (90, "3mo"), (150, "6mo"),
         (365, "1y"), (400, "2y"), (730, "2y"), (731, "5y"), (3000, "5y")],
    )
    def test_days_are_rounded_UP_to_a_supported_period(self, monkeypatch, days, period):
        # Rounding down would silently fetch less history than requested.
        seen = {}

        def capture(ticker, **kwargs):
            seen.update(kwargs, ticker=ticker)
            return fake_yahoo_frame()

        monkeypatch.setattr(yfinance_provider.yf, "download", capture)
        yfinance_provider.YFinanceProvider().get_price_history("TCS", days)
        assert seen["period"] == period
        assert seen["ticker"] == "TCS.NS"


class TestYFinanceFundamentals:
    def fake_ticker(self, info):
        return lambda ticker: types.SimpleNamespace(info=info)

    def test_maps_yahoo_fields_to_our_names(self, monkeypatch):
        info = {
            "currentPrice": 100, "trailingPE": 20, "trailingEps": 5, "revenueGrowth": 0.1,
            "earningsGrowth": 0.2, "returnOnEquity": 0.3, "debtToEquity": 40,
            "marketCap": 1_000, "dividendYield": 1.2, "sector": "Energy",
            "industry": "Oil", "fiftyTwoWeekHigh": 120, "fiftyTwoWeekLow": 80,
        }
        monkeypatch.setattr(yfinance_provider.yf, "Ticker", self.fake_ticker(info))
        out = yfinance_provider.YFinanceFundamentalsProvider().get_fundamentals("abc")
        assert out["Company"] == "ABC"
        assert out["PE Ratio"] == 20
        assert out["Sector"] == "Energy"
        assert out["52 Week Low"] == 80

    def test_missing_fields_become_none_not_errors(self, monkeypatch):
        monkeypatch.setattr(yfinance_provider.yf, "Ticker", self.fake_ticker({"sector": "Energy"}))
        out = yfinance_provider.YFinanceFundamentalsProvider().get_fundamentals("abc")
        assert out["PE Ratio"] is None
        assert out["ROE"] is None
        assert out["Sector"] == "Energy"

    def test_empty_info_means_symbol_not_found(self, monkeypatch):
        monkeypatch.setattr(yfinance_provider.yf, "Ticker", self.fake_ticker({}))
        with pytest.raises(base.SymbolNotFound):
            yfinance_provider.YFinanceFundamentalsProvider().get_fundamentals("nope")


# ---------------------------------------------------------------------------
# Zerodha provider (fake Kite client; NOT a live-API test)
# ---------------------------------------------------------------------------
@pytest.fixture
def no_zerodha_config(monkeypatch, tmp_path):
    """A machine with no Zerodha credentials and no cached session."""
    import config

    monkeypatch.setattr(config, "ZERODHA_API_KEY", None)
    monkeypatch.setattr(config, "ZERODHA_ACCESS_TOKEN", None)
    return tmp_path


@pytest.fixture
def fake_kiteconnect(monkeypatch):
    """Pretend the optional `kiteconnect` package is installed."""
    monkeypatch.setitem(sys.modules, "kiteconnect", types.ModuleType("kiteconnect"))


def zerodha(tmp_path, **kwargs):
    return ZerodhaProvider(
        token_cache_path=tmp_path / "session.json",
        instruments_cache_path=tmp_path / "instruments.json",
        **kwargs,
    )


class TestZerodhaReadiness:
    def test_missing_package_gives_install_instructions(self, monkeypatch, no_zerodha_config):
        monkeypatch.setitem(sys.modules, "kiteconnect", None)  # forces ImportError
        with pytest.raises(base.ProviderNotConfigured) as error:
            zerodha(no_zerodha_config).ensure_ready()
        assert "pip install kiteconnect" in str(error.value)

    def test_missing_api_key_is_named(self, fake_kiteconnect, no_zerodha_config):
        with pytest.raises(base.ProviderNotConfigured) as error:
            zerodha(no_zerodha_config).ensure_ready()
        assert "ZERODHA_API_KEY" in str(error.value)

    def test_missing_token_points_at_the_login_script(self, fake_kiteconnect, no_zerodha_config):
        with pytest.raises(base.ProviderNotConfigured) as error:
            zerodha(no_zerodha_config, api_key="key").ensure_ready()
        assert "zerodha_login.py" in str(error.value)

    def test_explicit_token_is_enough(self, fake_kiteconnect, no_zerodha_config):
        provider = zerodha(no_zerodha_config, api_key="key", access_token="tok")
        provider.ensure_ready()
        assert provider.is_ready()

    def test_is_ready_is_false_not_an_exception_when_unconfigured(self, fake_kiteconnect, no_zerodha_config):
        assert zerodha(no_zerodha_config).is_ready() is False


class TestZerodhaTokenCache:
    def write_session(self, tmp_path, generated_at, token="cached-token"):
        import json

        (tmp_path / "session.json").write_text(
            json.dumps({"access_token": token, "generated_at": generated_at.isoformat()})
        )

    def test_token_from_today_is_used(self, fake_kiteconnect, no_zerodha_config):
        self.write_session(no_zerodha_config, datetime.now())
        provider = zerodha(no_zerodha_config, api_key="key")
        assert provider._read_cached_access_token() == "cached-token"
        provider.ensure_ready()

    def test_token_from_two_days_ago_is_treated_as_expired(self, no_zerodha_config):
        # Kite tokens die at 6 AM the next morning; a stale one must not be
        # handed out only to fail later with a confusing 403.
        self.write_session(no_zerodha_config, datetime.now() - timedelta(days=2))
        assert zerodha(no_zerodha_config)._read_cached_access_token() is None

    @pytest.mark.parametrize("content", ["{not json", "[]", "{}", '{"access_token": "x"}'])
    def test_corrupt_or_incomplete_cache_is_ignored(self, no_zerodha_config, content):
        (no_zerodha_config / "session.json").write_text(content)
        assert zerodha(no_zerodha_config)._read_cached_access_token() is None

    def test_missing_cache_file_is_ignored(self, no_zerodha_config):
        assert zerodha(no_zerodha_config)._read_cached_access_token() is None


class FakeKite:
    def __init__(self, candles=None, error=None):
        self.candles = candles
        self.error = error
        self.calls = []

    def historical_data(self, **kwargs):
        self.calls.append(kwargs)
        if self.error:
            raise self.error
        return self.candles


def ist_candle(day, close):
    ist = timezone(timedelta(hours=5, minutes=30))
    return {"date": datetime(2026, 8, day, tzinfo=ist), "open": close, "high": close + 1,
            "low": close - 1, "close": close, "volume": 100}


@pytest.fixture
def wired_zerodha(monkeypatch, no_zerodha_config):
    """A ZerodhaProvider with a fake Kite client and instrument map injected."""
    monkeypatch.setattr("providers.zerodha_provider.time.sleep", lambda _s: None)

    def build(candles=None, error=None):
        provider = zerodha(no_zerodha_config)
        provider._kite = FakeKite(candles, error)
        provider._instrument_tokens = {"TCS": 2953217}
        return provider

    return build


class TestZerodhaPriceHistory:
    def test_converts_kite_candles_to_the_standard_schema(self, wired_zerodha):
        # Deliberately out of order, to prove the output is sorted.
        provider = wired_zerodha([ist_candle(20, 3), ist_candle(18, 1), ist_candle(19, 2)])
        df = provider.get_price_history("TCS", 30)
        assert list(df.columns) == base.PRICE_HISTORY_COLUMNS
        assert list(df["Close"]) == [1, 2, 3]

    def test_timezone_is_stripped_so_providers_are_interchangeable(self, wired_zerodha):
        df = wired_zerodha([ist_candle(18, 1)]).get_price_history("TCS", 30)
        assert df["Date"].dt.tz is None

    def test_requests_daily_candles_for_the_right_instrument(self, wired_zerodha):
        provider = wired_zerodha([ist_candle(18, 1)])
        provider.get_price_history("tcs", 30)
        [call] = provider._kite.calls
        assert call["instrument_token"] == 2953217
        assert call["interval"] == "day"

    def test_unlisted_symbol_is_symbol_not_found(self, wired_zerodha):
        with pytest.raises(base.SymbolNotFound):
            wired_zerodha([ist_candle(18, 1)]).get_price_history("NOPE", 30)

    def test_no_candles_is_symbol_not_found(self, wired_zerodha):
        with pytest.raises(base.SymbolNotFound):
            wired_zerodha([]).get_price_history("TCS", 30)

    def test_api_errors_become_provider_errors(self, wired_zerodha):
        with pytest.raises(base.ProviderError) as error:
            wired_zerodha(error=RuntimeError("token expired")).get_price_history("TCS", 30)
        assert "token expired" in str(error.value)


# ---------------------------------------------------------------------------
# stock_registry
# ---------------------------------------------------------------------------
class TestSymbolValidation:
    @pytest.mark.parametrize("symbol", ["TCS", "tcs", " TCS ", "M&M", "BAJAJ-AUTO", "3MINDIA", "A_B"])
    def test_real_nse_style_symbols_are_valid(self, symbol):
        assert stock_registry.is_valid_symbol(symbol)

    @pytest.mark.parametrize("symbol", ["", "   ", None, "../etc/passwd", "A B", "TCS/../X", "X" * 31, "TCS;rm"])
    def test_unsafe_or_meaningless_input_is_rejected(self, symbol):
        # Symbols become filenames, so path separators must never get through.
        assert not stock_registry.is_valid_symbol(symbol)

    def test_normalize(self):
        assert stock_registry.normalize_symbol("  tcs ") == "TCS"
        assert stock_registry.normalize_symbol(None) == ""
