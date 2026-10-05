"""Tests for stock_store.py - the one gateway to everything in data/."""

import json

import pytest

import stock_store
from tests.conftest import FULL_FUNDAMENTALS, make_price_frame


class TestDiscovery:
    def test_empty_directory_has_no_symbols(self, data_dir):
        assert stock_store.discover_symbols() == []

    def test_symbols_are_sorted_and_uppercase(self, add_stock):
        for symbol in ["ZED", "ALPHA", "MID"]:
            add_stock(symbol)
        assert stock_store.discover_symbols() == ["ALPHA", "MID", "ZED"]

    def test_info_files_and_unrelated_files_are_not_symbols(self, data_dir, add_stock):
        add_stock("AAA")
        (data_dir / "notes.txt").write_text("hi")
        assert stock_store.discover_symbols() == ["AAA"]

    def test_missing_data_directory_is_not_an_error(self, data_dir, monkeypatch):
        monkeypatch.setattr(stock_store, "DATA_DIR", data_dir / "does-not-exist")
        assert stock_store.discover_symbols() == []

    def test_complete_data_needs_both_files(self, add_stock):
        add_stock("FULL")
        add_stock("PRICEONLY", fundamentals=None)
        assert stock_store.has_complete_data("FULL")
        assert not stock_store.has_complete_data("PRICEONLY")
        assert not stock_store.has_complete_data("NOTHING")


class TestLoadPriceHistory:
    def test_loads_and_types_columns(self, add_stock):
        add_stock("AAA", rows=30)
        df = stock_store.load_price_history("AAA")
        assert len(df) == 30
        assert str(df["Date"].dtype).startswith("datetime64")
        assert df["Close"].dtype.kind == "f"

    def test_missing_file_raises_file_not_found(self, data_dir):
        with pytest.raises(FileNotFoundError):
            stock_store.load_price_history("NOPE")

    def test_file_without_required_columns_raises_data_file_error(self, data_dir):
        (data_dir / "BAD.csv").write_text("foo,bar\n1,2\n")
        with pytest.raises(stock_store.DataFileError):
            stock_store.load_price_history("BAD")

    def test_file_with_only_garbage_rows_raises_data_file_error(self, data_dir):
        (data_dir / "JUNK.csv").write_text("Date,Close\nnot-a-date,abc\n")
        with pytest.raises(stock_store.DataFileError):
            stock_store.load_price_history("JUNK")

    def test_bad_rows_are_dropped_and_good_rows_kept(self, data_dir):
        (data_dir / "MIX.csv").write_text(
            "Date,Close\n2026-01-02,10\nnot-a-date,11\n2026-01-03,abc\n2026-01-04,12\n"
        )
        df = stock_store.load_price_history("MIX")
        assert list(df["Close"]) == [10.0, 12.0]

    def test_rows_are_sorted_oldest_first(self, data_dir):
        (data_dir / "ORD.csv").write_text("Date,Close\n2026-01-03,3\n2026-01-01,1\n2026-01-02,2\n")
        assert list(stock_store.load_price_history("ORD")["Close"]) == [1.0, 2.0, 3.0]

    def test_callers_get_a_copy_so_mutation_cannot_leak(self, add_stock):
        # calculate_indicators() adds columns to the frame it receives. If
        # the cached object were handed out directly, one request's columns
        # would leak into the next request.
        add_stock("AAA")
        first = stock_store.load_price_history("AAA")
        first["POLLUTION"] = 1
        assert "POLLUTION" not in stock_store.load_price_history("AAA").columns

    def test_cache_notices_when_the_file_is_rewritten(self, data_dir, add_stock):
        add_stock("AAA", rows=30)
        assert len(stock_store.load_price_history("AAA")) == 30

        make_price_frame(rows=45).to_csv(data_dir / "AAA.csv", index=False)
        assert len(stock_store.load_price_history("AAA")) == 45

    def test_sufficient_history_threshold(self, add_stock):
        add_stock("SHORT", rows=49)
        add_stock("ENOUGH", rows=50)
        assert not stock_store.has_sufficient_history("SHORT")
        assert stock_store.has_sufficient_history("ENOUGH")
        assert not stock_store.has_sufficient_history("MISSING")


class TestLatestClose:
    def test_matches_the_last_row_of_a_full_parse(self, add_stock):
        add_stock("AAA", rows=120)
        expected = round(float(stock_store.load_price_history("AAA").iloc[-1]["Close"]), 2)
        assert stock_store.latest_close("AAA") == expected

    def test_large_file_still_returns_the_last_row(self, add_stock):
        # ~500 rows is well over the 8 KB tail window, so this exercises the
        # seek-to-the-end path rather than reading the whole file.
        add_stock("BIG", rows=500)
        expected = round(float(stock_store.load_price_history("BIG").iloc[-1]["Close"]), 2)
        assert stock_store.latest_close("BIG") == expected

    def test_trailing_blank_lines_are_ignored(self, data_dir):
        (data_dir / "TAIL.csv").write_text("Date,Close\n2026-01-01,10\n2026-01-02,42.5\n\n\n")
        assert stock_store.latest_close("TAIL") == 42.5

    def test_unparseable_last_line_falls_back_to_previous_row(self, data_dir):
        (data_dir / "ODD.csv").write_text("Date,Close\n2026-01-01,10\n2026-01-02,oops\n")
        assert stock_store.latest_close("ODD") == 10.0

    def test_missing_file_is_none(self, data_dir):
        assert stock_store.latest_close("NOPE") is None

    def test_file_without_close_column_is_none_not_an_exception(self, data_dir):
        (data_dir / "NOCLOSE.csv").write_text("Date,Open\n2026-01-01,5\n")
        assert stock_store.latest_close("NOCLOSE") is None

    def test_empty_file_is_none(self, data_dir):
        (data_dir / "EMPTY.csv").write_text("")
        assert stock_store.latest_close("EMPTY") is None

    def test_result_is_rounded_to_two_decimals(self, data_dir):
        (data_dir / "RND.csv").write_text("Date,Close\n2026-01-01,10.98765\n")
        assert stock_store.latest_close("RND") == 10.99


class TestIsPriceFileValid:
    def test_real_price_file_is_valid(self, add_stock):
        add_stock("AAA")
        assert stock_store.is_price_file_valid("AAA")

    def test_missing_file_is_invalid(self, data_dir):
        assert not stock_store.is_price_file_valid("NOPE")

    def test_wrong_header_is_invalid(self, data_dir):
        (data_dir / "WRONG.csv").write_text("name,age\nbob,3\n")
        assert not stock_store.is_price_file_valid("WRONG")


class TestFundamentals:
    def test_roundtrip(self, add_stock):
        add_stock("AAA")
        assert stock_store.load_fundamentals("AAA")["Sector"] == FULL_FUNDAMENTALS["Sector"]

    def test_missing_file_raises_file_not_found(self, data_dir):
        with pytest.raises(FileNotFoundError):
            stock_store.load_fundamentals("NOPE")

    def test_malformed_json_raises_data_file_error(self, data_dir):
        (data_dir / "BAD_info.json").write_text("{not valid json")
        with pytest.raises(stock_store.DataFileError):
            stock_store.load_fundamentals("BAD")

    def test_json_that_is_not_an_object_raises_data_file_error(self, data_dir):
        (data_dir / "LIST_info.json").write_text("[1, 2, 3]")
        with pytest.raises(stock_store.DataFileError):
            stock_store.load_fundamentals("LIST")


class TestWriting:
    def test_save_and_reload_price_history(self, data_dir):
        stock_store.save_price_history("NEW", make_price_frame(rows=25))
        assert len(stock_store.load_price_history("NEW")) == 25

    def test_save_and_reload_fundamentals(self, data_dir):
        stock_store.save_fundamentals("NEW", {"Sector": "Energy", "PE Ratio": None})
        loaded = stock_store.load_fundamentals("NEW")
        assert loaded == {"Sector": "Energy", "PE Ratio": None}

    def test_failed_write_leaves_the_original_file_untouched(self, data_dir):
        target = data_dir / "KEEP.json"
        target.write_text(json.dumps({"original": True}))

        def explode_halfway(temp_path):
            with open(temp_path, "w") as handle:
                handle.write("partial garbage")
            raise RuntimeError("network dropped mid-write")

        with pytest.raises(RuntimeError):
            stock_store._atomic_write(target, explode_halfway)

        assert json.loads(target.read_text()) == {"original": True}

    def test_failed_write_leaves_no_temp_files_behind(self, data_dir):
        target = data_dir / "KEEP.json"

        with pytest.raises(RuntimeError):
            stock_store._atomic_write(target, lambda _temp: (_ for _ in ()).throw(RuntimeError()))

        assert list(data_dir.glob("*.tmp")) == []

    def test_write_creates_missing_parent_directory(self, tmp_path):
        target = tmp_path / "nested" / "deeper" / "file.txt"
        stock_store._atomic_write(target, lambda temp: open(temp, "w").write("ok"))
        assert target.read_text() == "ok"
