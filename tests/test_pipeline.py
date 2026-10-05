"""
Tests for the stock-management pipeline: manage_stocks.py, fetch_data.py and
company_data.py.

The whole add/update workflow runs here with FAKE providers writing into a
temp data/ directory - no network, and no risk to your real stocks.
"""

import sys

import pytest

import manage_stocks
import stock_store
from providers import base
from tests.conftest import FULL_FUNDAMENTALS, make_price_frame


class FakeMarketProvider(base.MarketDataProvider):
    name = "fake"
    display_name = "Fake prices"

    def __init__(self, fail_for=(), ready=True):
        self.fail_for = set(fail_for)
        self.ready = ready
        self.requested = []

    def ensure_ready(self):
        if not self.ready:
            raise base.ProviderNotConfigured("fake provider is not configured")

    def get_price_history(self, symbol, days):
        self.requested.append(symbol)
        if symbol in self.fail_for:
            raise base.SymbolNotFound(f"no data for {symbol}")
        return make_price_frame(rows=60)


class FakeFundamentalsProvider(base.FundamentalsProvider):
    name = "fake"
    display_name = "Fake fundamentals"

    def __init__(self, fail_for=()):
        self.fail_for = set(fail_for)

    def get_fundamentals(self, symbol):
        if symbol in self.fail_for:
            raise base.ProviderError(f"fundamentals down for {symbol}")
        return dict(FULL_FUNDAMENTALS, Company=symbol)


@pytest.fixture
def fakes(monkeypatch):
    """Route manage_stocks at fake providers; returns (market, fundamentals)."""
    market = FakeMarketProvider()
    fundamentals = FakeFundamentalsProvider()
    monkeypatch.setattr(manage_stocks, "get_market_data_provider", lambda: market)
    monkeypatch.setattr(manage_stocks, "get_fundamentals_provider", lambda: fundamentals)
    return market, fundamentals


def run_cli(monkeypatch, *args):
    """Run manage_stocks.main() with the given argv; return its exit code."""
    monkeypatch.setattr(sys, "argv", ["manage_stocks.py", *args])
    with pytest.raises(SystemExit) as exit_info:
        manage_stocks.main()
    return exit_info.value.code


class TestProcessSymbol:
    def test_success_writes_both_files(self, data_dir):
        symbol, ok, error = manage_stocks.process_symbol(
            "abc", FakeMarketProvider(), FakeFundamentalsProvider()
        )
        assert (symbol, ok, error) == ("ABC", True, None)
        assert stock_store.has_complete_data("ABC")

    def test_price_failure_is_reported_and_writes_nothing(self, data_dir):
        _, ok, error = manage_stocks.process_symbol(
            "ABC", FakeMarketProvider(fail_for={"ABC"}), FakeFundamentalsProvider()
        )
        assert ok is False
        assert "price history" in error
        assert not stock_store.has_price_history("ABC")

    def test_fundamentals_failure_keeps_the_price_file_for_a_cheap_retry(self, data_dir):
        _, ok, error = manage_stocks.process_symbol(
            "ABC", FakeMarketProvider(), FakeFundamentalsProvider(fail_for={"ABC"})
        )
        assert ok is False
        assert "fundamentals" in error
        assert stock_store.has_price_history("ABC")
        assert not stock_store.has_fundamentals("ABC")

    @pytest.mark.parametrize("bad", ["../evil", "A B", "", "X" * 40])
    def test_invalid_symbols_are_rejected_before_touching_a_provider(self, data_dir, bad):
        market = FakeMarketProvider()
        _, ok, error = manage_stocks.process_symbol(bad, market, FakeFundamentalsProvider())
        assert ok is False
        assert "valid" in error.lower()
        assert market.requested == []

    def test_update_overwrites_existing_data(self, data_dir):
        manage_stocks.process_symbol("ABC", FakeMarketProvider(), FakeFundamentalsProvider())
        first = stock_store.load_price_history("ABC")
        assert len(first) == 60
        # Re-running is an ordinary update, not an error.
        _, ok, _ = manage_stocks.process_symbol("ABC", FakeMarketProvider(), FakeFundamentalsProvider())
        assert ok is True


class TestRunBatch:
    def test_one_failure_does_not_stop_the_rest(self, data_dir, monkeypatch):
        market = FakeMarketProvider(fail_for={"BBB"})
        monkeypatch.setattr(manage_stocks, "get_market_data_provider", lambda: market)
        monkeypatch.setattr(manage_stocks, "get_fundamentals_provider", FakeFundamentalsProvider)

        assert manage_stocks.run_batch(["AAA", "BBB", "CCC"]) is False
        assert stock_store.has_complete_data("AAA")
        assert not stock_store.has_complete_data("BBB")
        assert stock_store.has_complete_data("CCC")

    def test_all_success_returns_true(self, data_dir, fakes):
        assert manage_stocks.run_batch(["AAA", "BBB"]) is True

    def test_unconfigured_provider_fails_fast_without_fetching(self, data_dir, monkeypatch, capsys):
        market = FakeMarketProvider(ready=False)
        monkeypatch.setattr(manage_stocks, "get_market_data_provider", lambda: market)
        monkeypatch.setattr(manage_stocks, "get_fundamentals_provider", FakeFundamentalsProvider)

        assert manage_stocks.run_batch(["AAA", "BBB"]) is False
        assert market.requested == []  # never even tried
        assert "not usable" in capsys.readouterr().out

    def test_summary_names_the_failures(self, data_dir, monkeypatch, capsys):
        monkeypatch.setattr(manage_stocks, "get_market_data_provider", lambda: FakeMarketProvider(fail_for={"BBB"}))
        monkeypatch.setattr(manage_stocks, "get_fundamentals_provider", FakeFundamentalsProvider)
        manage_stocks.run_batch(["AAA", "BBB"])
        out = capsys.readouterr().out
        assert "1/2 succeeded" in out
        assert "Failed: BBB" in out


class TestCommandLine:
    def test_add_creates_the_stock_and_exits_zero(self, data_dir, fakes, monkeypatch):
        assert run_cli(monkeypatch, "add", "newco") == 0
        assert stock_store.has_complete_data("NEWCO")

    def test_add_multiple_symbols(self, data_dir, fakes, monkeypatch):
        assert run_cli(monkeypatch, "add", "AAA", "BBB") == 0
        assert stock_store.discover_symbols() == ["AAA", "BBB"]

    def test_failed_add_exits_nonzero(self, data_dir, monkeypatch):
        monkeypatch.setattr(manage_stocks, "get_market_data_provider", lambda: FakeMarketProvider(fail_for={"AAA"}))
        monkeypatch.setattr(manage_stocks, "get_fundamentals_provider", FakeFundamentalsProvider)
        assert run_cli(monkeypatch, "add", "AAA") == 1

    def test_update_all_refreshes_every_discovered_stock(self, data_dir, add_stock, fakes, monkeypatch):
        add_stock("AAA", rows=10)
        add_stock("BBB", rows=10)
        market, _ = fakes
        assert run_cli(monkeypatch, "update-all") == 0
        assert sorted(market.requested) == ["AAA", "BBB"]
        # The fake returns 60 rows, so the 10-row files were replaced.
        assert len(stock_store.load_price_history("AAA")) == 60

    def test_update_all_with_nothing_tracked_is_a_clean_no_op(self, data_dir, fakes, monkeypatch, capsys):
        assert run_cli(monkeypatch, "update-all") == 0
        assert "nothing to update" in capsys.readouterr().out.lower()

    def test_no_hardcoded_universe_new_stock_appears_in_update_all(self, data_dir, fakes, monkeypatch):
        # The core promise of the architecture: adding a stock needs no code
        # change, and it is automatically part of every later bulk update.
        run_cli(monkeypatch, "add", "BRANDNEW")
        market, _ = fakes
        market.requested.clear()
        run_cli(monkeypatch, "update-all")
        assert market.requested == ["BRANDNEW"]

    def test_list_flags_incomplete_stocks(self, data_dir, add_stock, monkeypatch, capsys):
        add_stock("GOOD")
        add_stock("HALF", fundamentals=None)
        assert run_cli(monkeypatch, "list") == 0
        out = capsys.readouterr().out
        assert "GOOD" in out
        assert "HALF  <-- missing fundamentals" in out

    def test_list_on_an_empty_universe_explains_how_to_start(self, data_dir, monkeypatch, capsys):
        assert run_cli(monkeypatch, "list") == 0
        assert "manage_stocks.py add" in capsys.readouterr().out

    def test_add_warns_when_the_stock_already_exists(self, data_dir, add_stock, fakes, monkeypatch, capsys):
        add_stock("AAA")
        run_cli(monkeypatch, "add", "AAA")
        assert "already present" in capsys.readouterr().out

    def test_a_subcommand_is_required(self, monkeypatch):
        monkeypatch.setattr(sys, "argv", ["manage_stocks.py"])
        with pytest.raises(SystemExit) as exit_info:
            manage_stocks.main()
        assert exit_info.value.code == 2  # argparse usage error


class TestFetchModules:
    def test_fetch_price_history_saves_via_the_provider(self, data_dir):
        import fetch_data

        path = fetch_data.fetch_price_history("ABC", provider=FakeMarketProvider(), days=30)
        assert path.name == "ABC.csv"
        assert len(stock_store.load_price_history("ABC")) == 60

    def test_fetch_company_info_saves_via_the_provider(self, data_dir):
        import company_data

        path = company_data.fetch_company_info("ABC", provider=FakeFundamentalsProvider())
        assert path.name == "ABC_info.json"
        assert stock_store.load_fundamentals("ABC")["Company"] == "ABC"
