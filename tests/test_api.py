"""
Tests for api/main.py, exercised through FastAPI's TestClient.

TestClient calls the app in-process (no server, no port), so these run in
milliseconds. Each test gets its own throwaway data/ directory via the
`data_dir`/`add_stock`/`client` fixtures.
"""

import json

from tests.conftest import FULL_FUNDAMENTALS


def fundamentals(**overrides):
    return dict(FULL_FUNDAMENTALS, **overrides)


class TestHealthAndMeta:
    def test_health(self, client):
        assert client.get("/api/health").json() == {"status": "ok"}

    def test_meta_reports_provider_and_stock_count(self, client, add_stock):
        add_stock("AAA")
        body = client.get("/api/meta").json()
        assert body["stock_count"] == 1
        assert body["market_data_provider"]["name"] == "yfinance"
        assert body["market_data_provider"]["ready"] is True
        assert body["fundamentals_provider"]["name"] == "yfinance"
        assert body["market_cap_classification_loaded"] is True


class TestStockList:
    def test_empty_universe_is_an_empty_list_not_an_error(self, client):
        response = client.get("/api/stocks")
        assert response.status_code == 200
        assert response.json() == []

    def test_lists_complete_stocks_with_expected_fields(self, client, add_stock):
        add_stock("AAA")
        [entry] = client.get("/api/stocks").json()
        assert entry["symbol"] == "AAA"
        assert entry["sector"] == "Technology"
        assert entry["market_cap"] == FULL_FUNDAMENTALS["Market Cap"]
        assert isinstance(entry["current_price"], float)

    def test_unclassified_symbol_falls_back_gracefully(self, client, add_stock):
        add_stock("ZZZFAKE")
        [entry] = client.get("/api/stocks").json()
        assert entry["name"] == "ZZZFAKE"  # no AMFI entry -> symbol as name
        assert entry["market_cap_category"] is None  # never invents a category

    def test_amfi_classification_is_applied_for_known_symbols(self, client, add_stock):
        add_stock("TCS")
        [entry] = client.get("/api/stocks").json()
        assert entry["market_cap_category"] == "Large Cap"
        assert "Tata Consultancy" in entry["name"]

    def test_stock_without_fundamentals_is_not_listed(self, client, add_stock):
        add_stock("GOOD")
        add_stock("PRICEONLY", fundamentals=None)
        symbols = [s["symbol"] for s in client.get("/api/stocks").json()]
        assert symbols == ["GOOD"]

    def test_file_that_is_not_price_data_is_not_listed(self, client, add_stock, data_dir):
        add_stock("GOOD")
        (data_dir / "JUNK.csv").write_text("foo,bar\n1,2\n")
        (data_dir / "JUNK_info.json").write_text("{}")
        symbols = [s["symbol"] for s in client.get("/api/stocks").json()]
        assert symbols == ["GOOD"]

    def test_one_corrupt_info_file_does_not_break_the_list(self, client, add_stock, data_dir):
        add_stock("GOOD")
        add_stock("BAD")
        (data_dir / "BAD_info.json").write_text("{not json")
        response = client.get("/api/stocks")
        assert response.status_code == 200
        assert [s["symbol"] for s in response.json()] == ["GOOD"]

    def test_list_picks_up_new_stocks_without_a_restart(self, client, add_stock):
        add_stock("AAA")
        assert len(client.get("/api/stocks").json()) == 1
        add_stock("BBB")
        assert len(client.get("/api/stocks").json()) == 2

    def test_list_reflects_rewritten_data(self, client, add_stock):
        add_stock("AAA", start=100.0)
        before = client.get("/api/stocks").json()[0]["current_price"]
        add_stock("AAA", start=500.0)
        after = client.get("/api/stocks").json()[0]["current_price"]
        assert after > before

    def test_stock_with_no_readable_price_omits_the_key(self, client, add_stock, data_dir):
        # The frontend treats "key absent" as "don't show a price"; an
        # explicit null would make it try to format nothing.
        add_stock("AAA")
        (data_dir / "AAA.csv").write_text("Date,Close\n2026-01-01,abc\n")
        [entry] = client.get("/api/stocks").json()
        assert "current_price" not in entry


class TestStockDetail:
    def test_returns_analysis_for_a_complete_stock(self, client, add_stock):
        add_stock("AAA")
        response = client.get("/api/stocks/AAA")
        assert response.status_code == 200
        body = response.json()
        assert body["symbol"] == "AAA"
        assert body["overall_rating"]
        assert 0 <= body["overall_score"] <= 10
        assert body["confidence"] == 1.0
        assert body["history_days"] == 120
        assert body["pe_ratio"] == 18.0
        assert body["as_of"] == "2026-08-24"

    def test_symbol_is_case_insensitive(self, client, add_stock):
        add_stock("AAA")
        assert client.get("/api/stocks/aaa").json()["symbol"] == "AAA"

    def test_unknown_stock_is_404(self, client):
        assert client.get("/api/stocks/NOPE").status_code == 404

    def test_price_file_without_fundamentals_is_404(self, client, add_stock):
        add_stock("PRICEONLY", fundamentals=None)
        response = client.get("/api/stocks/PRICEONLY")
        assert response.status_code == 404
        assert "company data" in response.json()["detail"].lower()

    def test_malformed_price_file_is_422_not_500(self, client, add_stock, data_dir):
        add_stock("BAD")
        (data_dir / "BAD.csv").write_text("foo,bar\n1,2\n")
        assert client.get("/api/stocks/BAD").status_code == 422

    def test_empty_price_file_is_422_not_500(self, client, add_stock, data_dir):
        # REGRESSION: a zero-byte CSV (e.g. left by an interrupted download)
        # used to surface pandas' EmptyDataError as a 500.
        add_stock("EMPTY")
        (data_dir / "EMPTY.csv").write_text("")
        assert client.get("/api/stocks/EMPTY").status_code == 422

    def test_malformed_fundamentals_is_422_not_500(self, client, add_stock, data_dir):
        add_stock("BAD")
        (data_dir / "BAD_info.json").write_text("{nope")
        assert client.get("/api/stocks/BAD").status_code == 422

    def test_short_history_gives_nulls_and_insufficient_data(self, client, add_stock):
        add_stock("NEW", rows=10, fundamentals={"Company": "NEW"})
        response = client.get("/api/stocks/NEW")
        assert response.status_code == 200
        body = response.json()
        assert body["ma20"] is None
        assert body["ma50"] is None
        assert body["rsi"] is None
        assert body["trend"] == "Unknown"
        assert body["overall_rating"] == "Insufficient Data"
        assert body["confidence"] < 0.5

    def test_response_never_contains_nan_or_infinity(self, client, add_stock):
        # NaN is not valid JSON. Python's json.loads accepts it, but a
        # browser's JSON.parse throws - so check the raw text, not the
        # parsed body.
        add_stock("NEW", rows=10, fundamentals={"Company": "NEW"})
        text = client.get("/api/stocks/NEW").text
        assert "NaN" not in text
        assert "Infinity" not in text

    def test_all_fundamentals_missing_still_returns_a_rating(self, client, add_stock):
        add_stock("BARE", rows=120, fundamentals={"Company": "BARE"})
        body = client.get("/api/stocks/BARE").json()
        assert body["valuation_assessment"] == "Unknown"
        assert body["fundamentals_assessment"] == "Unknown"
        assert body["sector"] is None


class TestChart:
    def test_returns_all_four_ranges(self, client, add_stock):
        add_stock("AAA")
        body = client.get("/api/stocks/AAA/chart").json()
        assert set(body) == {"1M", "6M", "1Y", "5Y"}

    def test_points_have_the_expected_shape(self, client, add_stock):
        add_stock("AAA")
        point = client.get("/api/stocks/AAA/chart").json()["1Y"][-1]
        assert set(point) == {"date", "price", "dma20", "dma50"}

    def test_shorter_ranges_are_subsets_of_longer_ones(self, client, add_stock):
        add_stock("AAA", rows=300)
        body = client.get("/api/stocks/AAA/chart").json()
        assert 0 < len(body["1M"]) < len(body["6M"]) <= len(body["1Y"]) <= len(body["5Y"])

    def test_range_longer_than_history_returns_what_exists(self, client, add_stock):
        add_stock("AAA", rows=60)
        body = client.get("/api/stocks/AAA/chart").json()
        assert len(body["5Y"]) == 60  # no error, no invented data

    def test_early_moving_averages_are_null_not_nan(self, client, add_stock):
        add_stock("AAA", rows=60)
        response = client.get("/api/stocks/AAA/chart")
        assert "NaN" not in response.text
        points = response.json()["5Y"]
        assert points[0]["dma20"] is None
        assert points[0]["dma50"] is None
        assert points[-1]["dma50"] is not None

    def test_dates_are_iso_and_ascending(self, client, add_stock):
        add_stock("AAA")
        dates = [p["date"] for p in client.get("/api/stocks/AAA/chart").json()["5Y"]]
        assert dates == sorted(dates)
        assert len(dates[0]) == 10  # YYYY-MM-DD

    def test_unknown_stock_is_404(self, client):
        assert client.get("/api/stocks/NOPE/chart").status_code == 404

    def test_malformed_file_is_422(self, client, data_dir):
        (data_dir / "BAD.csv").write_text("foo,bar\n1,2\n")
        assert client.get("/api/stocks/BAD/chart").status_code == 422


class TestPeers:
    def test_returns_same_sector_stocks_only(self, client, add_stock):
        add_stock("TECH1")
        add_stock("TECH2")
        add_stock("OIL1", fundamentals=fundamentals(Sector="Energy"))
        body = client.get("/api/stocks/TECH1/peers").json()
        assert body["sector"] == "Technology"
        assert [p["symbol"] for p in body["peers"]] == ["TECH1", "TECH2"]

    def test_roe_and_growth_are_converted_to_percentages(self, client, add_stock):
        add_stock("AAA")
        [peer] = client.get("/api/stocks/AAA/peers").json()["peers"]
        assert peer["roe"] == 20.0  # stored as 0.20
        assert peer["revenue_growth"] == 12.0
        assert peer["earnings_growth"] == 10.0

    def test_sector_averages_are_computed(self, client, add_stock):
        add_stock("A", fundamentals=fundamentals(**{"PE Ratio": 10.0, "ROE": 0.10}))
        add_stock("B", fundamentals=fundamentals(**{"PE Ratio": 20.0, "ROE": 0.30}))
        average = client.get("/api/stocks/A/peers").json()["sector_average"]
        assert average == {"pe": 15.0, "roe": 20.0}

    def test_missing_metrics_are_skipped_in_averages(self, client, add_stock):
        add_stock("A", fundamentals=fundamentals(**{"PE Ratio": 10.0}))
        add_stock("B", fundamentals=fundamentals(**{"PE Ratio": None}))
        assert client.get("/api/stocks/A/peers").json()["sector_average"]["pe"] == 10.0

    def test_stock_with_no_sector_has_no_peers(self, client, add_stock):
        add_stock("LONER", fundamentals=fundamentals(Sector=None))
        body = client.get("/api/stocks/LONER/peers").json()
        assert body == {"sector": None, "peers": [], "sector_average": None}

    def test_unknown_stock_is_404(self, client):
        assert client.get("/api/stocks/NOPE/peers").status_code == 404

    def test_peer_with_corrupt_fundamentals_is_skipped_not_fatal(
        self, client, add_stock, data_dir
    ):
        add_stock("GOOD")
        add_stock("BAD")
        # Corrupt AFTER the list was built to hit the per-peer read path.
        client.get("/api/stocks")
        (data_dir / "BAD_info.json").write_text("{nope")
        response = client.get("/api/stocks/GOOD/peers")
        assert response.status_code == 200
        assert [p["symbol"] for p in response.json()["peers"]] == ["GOOD"]


class TestCors:
    def test_allowed_origin_gets_cors_headers(self, client):
        response = client.get("/api/health", headers={"Origin": "http://localhost:5173"})
        assert response.headers["access-control-allow-origin"] == "http://localhost:5173"

    def test_unknown_origin_gets_no_cors_headers(self, client):
        response = client.get("/api/health", headers={"Origin": "http://evil.example"})
        assert "access-control-allow-origin" not in response.headers


def test_openapi_schema_is_generated(client):
    # FastAPI builds interactive docs at /docs from this; if it breaks, so do the docs.
    schema = client.get("/openapi.json").json()
    assert "/api/stocks/{stock_name}" in schema["paths"]
    json.dumps(schema)  # must be serialisable
