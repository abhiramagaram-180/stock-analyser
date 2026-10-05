"""Tests for analysis.py - technical indicators computed from price history."""

import math

import numpy as np
import pandas as pd
import pytest

import analysis
from tests.conftest import make_price_frame


def frame_from_closes(closes):
    """A price frame with an exact, hand-chosen Close series."""
    df = make_price_frame(rows=len(closes))
    df["Close"] = np.asarray(closes, dtype=float)
    return df


class TestClean:
    """_clean() exists so NaN never reaches the JSON response."""

    @pytest.mark.parametrize("bad", [None, float("nan"), float("inf"), float("-inf"), "abc", []])
    def test_unusable_values_become_none(self, bad):
        assert analysis._clean(bad) is None

    def test_numpy_floats_become_plain_python_floats(self):
        value = analysis._clean(np.float64(3.5))
        assert value == 3.5
        assert type(value) is float

    def test_normal_numbers_pass_through(self):
        assert analysis._clean(0) == 0.0
        assert analysis._clean(-2.5) == -2.5


class TestMovingAverages:
    def test_ma20_and_ma50_match_hand_calculation(self):
        closes = np.linspace(100, 200, 80)
        out = analysis.calculate_indicators(frame_from_closes(closes))
        assert out["MA20"] == pytest.approx(closes[-20:].mean())
        assert out["MA50"] == pytest.approx(closes[-50:].mean())

    def test_current_price_is_the_last_close(self):
        closes = np.linspace(100, 200, 80)
        out = analysis.calculate_indicators(frame_from_closes(closes))
        assert out["Current Price"] == pytest.approx(200.0)


class TestTrend:
    def test_steady_rise_is_bullish(self):
        out = analysis.calculate_indicators(frame_from_closes(np.linspace(100, 200, 80)))
        assert out["Trend"] == "Bullish"

    def test_steady_fall_is_bearish(self):
        out = analysis.calculate_indicators(frame_from_closes(np.linspace(200, 100, 80)))
        assert out["Trend"] == "Bearish"

    def test_dip_after_a_rise_is_neutral(self):
        # Long climb, then a sharp one-day drop: below the 20 DMA but still
        # above the 50 DMA -> mixed signals.
        closes = list(np.linspace(100, 200, 79)) + [170.0]
        out = analysis.calculate_indicators(frame_from_closes(closes))
        assert out["Trend"] == "Neutral"


class TestInsufficientHistory:
    def test_ten_rows_yields_none_not_nan(self):
        out = analysis.calculate_indicators(make_price_frame(rows=10))
        assert out["MA20"] is None
        assert out["MA50"] is None
        assert out["RSI"] is None
        assert out["Trend"] == "Unknown"

    def test_between_20_and_50_rows_has_ma20_only(self):
        out = analysis.calculate_indicators(make_price_frame(rows=30))
        assert out["MA20"] is not None
        assert out["MA50"] is None
        # No 50 DMA means the overall trend cannot be judged - and must say
        # so instead of quietly reporting "Neutral".
        assert out["Trend"] == "Unknown"

    @pytest.mark.parametrize("rows", [2, 10, 30, 60, 120])
    def test_no_nan_or_inf_ever_escapes(self, rows):
        # NaN in an API response is invalid JSON and breaks the browser's
        # JSON.parse - the original bug this guards against.
        out = analysis.calculate_indicators(make_price_frame(rows=rows))
        for key, value in out.items():
            if isinstance(value, float):
                assert math.isfinite(value), f"{key} was {value}"


class TestRsi:
    def test_always_rising_saturates_at_100(self):
        # No down days -> average loss is zero -> RS is infinite. The code
        # must report 100, not infinity or an error.
        out = analysis.calculate_indicators(frame_from_closes(np.linspace(100, 200, 60)))
        assert out["RSI"] == pytest.approx(100.0)

    def test_always_falling_is_zero(self):
        out = analysis.calculate_indicators(frame_from_closes(np.linspace(200, 100, 60)))
        assert out["RSI"] == pytest.approx(0.0)

    def test_perfectly_flat_is_undefined_not_100(self):
        out = analysis.calculate_indicators(frame_from_closes([100.0] * 60))
        assert out["RSI"] is None

    def test_stays_within_0_to_100(self):
        out = analysis.calculate_indicators(make_price_frame(rows=200))
        assert 0 <= out["RSI"] <= 100


class TestMacd:
    def test_rising_market_is_positive(self):
        out = analysis.calculate_indicators(frame_from_closes(np.linspace(100, 200, 80)))
        assert out["MACD Trend"] == "Positive"
        assert out["MACD"] > out["MACD Signal"]

    def test_falling_market_is_negative(self):
        out = analysis.calculate_indicators(frame_from_closes(np.linspace(200, 100, 80)))
        assert out["MACD Trend"] == "Negative"


def test_calculate_indicators_adds_columns_to_the_frame_in_place():
    # Documented behaviour the chart endpoint relies on: it reads MA20/MA50
    # columns from the same frame after calling calculate_indicators().
    df = make_price_frame(rows=80)
    analysis.calculate_indicators(df)
    assert {"MA20", "MA50", "RSI", "MACD", "MACD_Signal"} <= set(df.columns)


def test_calculate_indicators_return_shape():
    out = analysis.calculate_indicators(make_price_frame(rows=80))
    assert set(out) == {
        "Current Price",
        "MA20",
        "MA50",
        "RSI",
        "MACD",
        "MACD Signal",
        "MACD Trend",
        "Trend",
    }
    assert isinstance(pd.Series(out)["MACD Trend"], str)
