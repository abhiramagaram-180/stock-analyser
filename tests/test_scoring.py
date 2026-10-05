"""Tests for scoring.py - the rule engine that turns numbers into ratings."""

import pytest

import scoring
from tests.conftest import FULL_FUNDAMENTALS


def indicators(**overrides):
    """A fully bullish indicator set; override fields to build other cases."""
    base = {
        "Current Price": 110.0,
        "MA20": 105.0,
        "MA50": 100.0,
        "RSI": 55.0,
        "MACD": 2.0,
        "MACD Signal": 1.0,
        "MACD Trend": "Positive",
        "Trend": "Bullish",
    }
    base.update(overrides)
    return base


def result(score, max_score, assessment="x"):
    """A stand-in for one assess_* result, for testing calculate_overall_score."""
    return {"Score": score, "Max Score": max_score, "Assessment": assessment, "Reasons": []}


# ---------------------------------------------------------------------------
# assess_technical
# ---------------------------------------------------------------------------
class TestTechnical:
    def test_fully_bullish_is_strong(self):
        out = scoring.assess_technical(indicators())
        assert (out["Score"], out["Max Score"], out["Assessment"]) == (3, 3, "Strong")

    def test_fully_bearish_is_very_weak(self):
        out = scoring.assess_technical(
            indicators(**{"Current Price": 90.0, "Trend": "Bearish"})
        )
        assert (out["Score"], out["Assessment"]) == (0, "Very Weak")

    def test_above_20_but_below_50_and_neutral_is_weak(self):
        out = scoring.assess_technical(
            indicators(**{"Current Price": 102.0, "MA20": 100.0, "MA50": 110.0, "Trend": "Neutral"})
        )
        assert (out["Score"], out["Max Score"], out["Assessment"]) == (1, 3, "Weak")

    def test_missing_50_dma_is_excluded_not_counted_as_zero(self):
        # A stock with < 50 days of history has no 50 DMA. That must shrink
        # the maximum score, not punish the stock with a zero.
        out = scoring.assess_technical(indicators(MA50=None))
        assert out["Max Score"] == 2
        assert out["Assessment"] == "Strong"

    def test_no_moving_averages_and_unknown_trend_is_unknown(self):
        out = scoring.assess_technical(indicators(MA20=None, MA50=None, Trend="Unknown"))
        assert out["Assessment"] == "Unknown"
        assert out["Max Score"] == 0


# ---------------------------------------------------------------------------
# assess_momentum
# ---------------------------------------------------------------------------
class TestMomentum:
    @pytest.mark.parametrize(
        ("rsi", "expected_score"),
        [
            (49.9, 0),  # just below the healthy band
            (50.0, 1),  # lower edge is inclusive
            (59.9, 1),
            (60.0, 1),  # "strong but getting high" still scores
            (69.9, 1),
            (70.0, 0),  # overbought earns nothing
            (25.0, 0),  # oversold earns nothing
            (30.0, 0),  # neutral-weak band
        ],
    )
    def test_rsi_bands(self, rsi, expected_score):
        # Make MACD bearish so only the RSI contributes to the score.
        out = scoring.assess_momentum(indicators(RSI=rsi, MACD=0.0, **{"MACD Signal": 1.0}))
        assert out["Score"] == expected_score

    def test_both_positive_is_positive(self):
        assert scoring.assess_momentum(indicators())["Assessment"] == "Positive"

    def test_one_of_two_is_mixed(self):
        out = scoring.assess_momentum(indicators(RSI=75.0))
        assert (out["Score"], out["Assessment"]) == (1, "Mixed")

    def test_none_of_two_is_weak(self):
        out = scoring.assess_momentum(indicators(RSI=25.0, MACD=0.0))
        assert (out["Score"], out["Assessment"]) == (0, "Weak")

    def test_missing_everything_is_unknown(self):
        out = scoring.assess_momentum(indicators(RSI=None, MACD=None, **{"MACD Signal": None}))
        assert out["Assessment"] == "Unknown"
        assert out["Max Score"] == 0


# ---------------------------------------------------------------------------
# assess_valuation
# ---------------------------------------------------------------------------
class TestValuation:
    @pytest.mark.parametrize(
        ("pe", "assessment", "score"),
        [
            (5, "Attractive", 3),
            (12, "Attractive", 3),  # boundary is inclusive
            (12.01, "Reasonable", 2),
            (20, "Reasonable", 2),
            (20.01, "Somewhat Expensive", 1),
            (30, "Somewhat Expensive", 1),
            (30.01, "Expensive", 0),
            (200, "Expensive", 0),
        ],
    )
    def test_pe_bands(self, pe, assessment, score):
        out = scoring.assess_valuation({"PE Ratio": pe})
        assert (out["Assessment"], out["Score"]) == (assessment, score)

    @pytest.mark.parametrize("pe", [None, 0, -12.5])
    def test_missing_or_negative_pe_is_unknown_and_excluded(self, pe):
        # Negative P/E = loss-making company: not "cheap", just not comparable.
        out = scoring.assess_valuation({"PE Ratio": pe})
        assert out["Assessment"] == "Unknown"
        assert out["Max Score"] == 0

    def test_key_absent_entirely_is_handled(self):
        assert scoring.assess_valuation({})["Assessment"] == "Unknown"


# ---------------------------------------------------------------------------
# assess_basic_fundamentals
# ---------------------------------------------------------------------------
class TestFundamentals:
    def test_all_positive_is_strong(self):
        out = scoring.assess_basic_fundamentals(FULL_FUNDAMENTALS)
        assert (out["Score"], out["Max Score"], out["Assessment"]) == (4, 4, "Strong")

    def test_all_negative_is_very_weak(self):
        out = scoring.assess_basic_fundamentals(
            {"EPS": -1, "Revenue Growth": -0.1, "Earnings Growth": -0.2, "ROE": 0.02}
        )
        assert (out["Score"], out["Assessment"]) == (0, "Very Weak")

    def test_no_data_is_unknown(self):
        out = scoring.assess_basic_fundamentals({})
        assert (out["Max Score"], out["Assessment"]) == (0, "Unknown")

    def test_missing_fields_shrink_the_maximum(self):
        out = scoring.assess_basic_fundamentals({"EPS": 5.0})
        assert (out["Score"], out["Max Score"]) == (1, 1)

    @pytest.mark.parametrize(
        ("roe", "scores"),
        [(0.15, True), (0.149, False), (0.10, False), (0.05, False)],
    )
    def test_roe_threshold_is_15_percent(self, roe, scores):
        out = scoring.assess_basic_fundamentals({"ROE": roe})
        assert (out["Score"] == 1) is scores

    def test_percentage_bands(self):
        # 3 of 4 = 75% -> Strong; 2 of 4 = 50% -> Moderate; 1 of 4 = 25% -> Weak.
        def with_positives(count):
            keys = ["EPS", "Revenue Growth", "Earnings Growth"]
            data = {"ROE": 0.02}  # ROE never scores here
            for index, key in enumerate(keys):
                data[key] = 1 if index < count else -1
            return scoring.assess_basic_fundamentals(data)["Assessment"]

        assert with_positives(3) == "Strong"
        assert with_positives(2) == "Moderate"
        assert with_positives(1) == "Weak"
        assert with_positives(0) == "Very Weak"


# ---------------------------------------------------------------------------
# assess_price_position
# ---------------------------------------------------------------------------
class TestPricePosition:
    def data(self, price, high=200.0, low=100.0):
        return {"Current Price": price, "52 Week High": high, "52 Week Low": low}

    def test_missing_data_is_unknown(self):
        assert scoring.assess_price_position({})["Assessment"] == "Unknown"

    @pytest.mark.parametrize(
        ("price", "expected"),
        [
            (195.0, "Near 52-week high"),
            (150.0, "Within 52-week range"),
            (105.0, "Near 52-week low"),
        ],
    )
    def test_position_labels(self, price, expected):
        assert scoring.assess_price_position(self.data(price))["Assessment"] == expected

    def test_zero_range_does_not_divide_by_zero(self):
        out = scoring.assess_price_position(self.data(100.0, high=100.0, low=100.0))
        assert out["Position"] == 50

    def test_zero_low_does_not_divide_by_zero(self):
        out = scoring.assess_price_position(self.data(50.0, high=100.0, low=0.0))
        assert out["Distance From Low"] is None


# ---------------------------------------------------------------------------
# calculate_overall_score
# ---------------------------------------------------------------------------
class TestOverallScore:
    def test_perfect_inputs_score_ten_with_full_confidence(self):
        full = result(1, 1)
        out = scoring.calculate_overall_score(full, full, full, full)
        assert out["Score"] == pytest.approx(10.0)
        assert out["Label"] == "Strong Setup"
        assert out["Confidence"] == 1.0

    def test_zero_inputs_are_weak_setup(self):
        zero = result(0, 1)
        out = scoring.calculate_overall_score(zero, zero, zero, zero)
        assert (out["Score"], out["Label"]) == (0, "Weak Setup")

    @pytest.mark.parametrize(
        ("fraction", "label"),
        [
            (0.90, "Strong Setup"),
            (0.75, "Positive"),
            (0.60, "Mixed"),
            (0.45, "Caution"),
            (0.20, "Weak Setup"),
        ],
    )
    def test_label_bands(self, fraction, label):
        part = result(fraction * 100, 100)
        out = scoring.calculate_overall_score(part, part, part, part)
        assert out["Label"] == label

    def test_no_data_at_all_is_insufficient(self):
        none = result(0, 0)
        out = scoring.calculate_overall_score(none, none, none, none)
        assert out["Label"] == "Insufficient Data"
        assert out["Confidence"] == 0.0

    def test_one_lucky_signal_cannot_produce_a_confident_rating(self):
        # REGRESSION TEST for a real bug: with only momentum available
        # (20% of the weight) and positive, re-normalising alone produced a
        # 10/10 "Strong Setup". The confidence floor must prevent that.
        out = scoring.calculate_overall_score(
            result(0, 0), result(2, 2), result(0, 0), result(0, 0)
        )
        assert out["Label"] == "Insufficient Data"
        assert out["Confidence"] == pytest.approx(0.2)

    def test_exactly_half_the_weight_is_enough_to_rate(self):
        # technical (0.30) + momentum (0.20) = 0.50, which meets the floor.
        out = scoring.calculate_overall_score(
            result(3, 3), result(2, 2), result(0, 0), result(0, 0)
        )
        assert out["Label"] == "Strong Setup"
        assert out["Confidence"] == pytest.approx(0.5)

    def test_missing_category_is_disclosed_in_reasons(self):
        out = scoring.calculate_overall_score(
            result(3, 3), result(2, 2), result(0, 0), result(4, 4)
        )
        assert any("valuation" in reason for reason in out["Reasons"])

    def test_missing_category_is_excluded_not_treated_as_zero(self):
        # Everything available is perfect, so the score must be 10 even
        # though valuation is missing.
        out = scoring.calculate_overall_score(
            result(3, 3), result(2, 2), result(0, 0), result(4, 4)
        )
        assert out["Score"] == pytest.approx(10.0)


# ---------------------------------------------------------------------------
# generate_warnings
# ---------------------------------------------------------------------------
class TestWarnings:
    def warn(self, ind=None, company=None):
        return scoring.generate_warnings(ind or indicators(), company or {})

    def test_healthy_stock_has_no_warnings(self):
        assert self.warn(company={"PE Ratio": 15, "Debt to Equity": 30}) == []

    def test_overbought_rsi(self):
        assert "RSI is in the overbought range." in self.warn(indicators(RSI=75))

    def test_high_but_not_overbought_rsi(self):
        warnings = self.warn(indicators(RSI=65))
        assert "RSI shows strong momentum but is getting high." in warnings

    def test_oversold_rsi(self):
        assert "RSI is in the oversold range." in self.warn(indicators(RSI=20))

    def test_bearish_trend(self):
        assert "The current price trend is bearish." in self.warn(indicators(Trend="Bearish"))

    def test_negative_macd(self):
        warnings = self.warn(indicators(MACD=0.5, **{"MACD Signal": 1.0}))
        assert "MACD momentum is currently negative." in warnings

    def test_high_pe(self):
        assert "P/E is relatively high." in self.warn(company={"PE Ratio": 30})

    def test_high_leverage(self):
        assert "Debt levels are high relative to equity." in self.warn(
            company={"Debt to Equity": 200}
        )

    def test_missing_values_produce_no_warnings_and_no_crash(self):
        empty = indicators(RSI=None, MACD=None, Trend="Unknown", **{"MACD Signal": None})
        assert self.warn(empty, {}) == []


# ---------------------------------------------------------------------------
# analyze_stock (integration of the pieces above)
# ---------------------------------------------------------------------------
def test_analyze_stock_returns_every_section():
    out = scoring.analyze_stock(indicators(), FULL_FUNDAMENTALS)
    assert set(out) == {
        "Technical",
        "Momentum",
        "Valuation",
        "Fundamentals",
        "Price Position",
        "Overall",
        "Warnings",
    }


def test_analyze_stock_survives_completely_empty_inputs():
    empty_indicators = {
        "Current Price": None,
        "MA20": None,
        "MA50": None,
        "RSI": None,
        "MACD": None,
        "MACD Signal": None,
        "MACD Trend": "Unknown",
        "Trend": "Unknown",
    }
    out = scoring.analyze_stock(empty_indicators, {})
    assert out["Overall"]["Label"] == "Insufficient Data"
