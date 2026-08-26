"""
scoring.py - turns indicators + fundamentals into assessments and a rating.

Every assess_* function here is defensive about missing data. Real stocks
routinely have gaps: a recently-listed company has no 50-day moving
average, some companies report no ROE, yfinance occasionally omits a field
entirely. The rule throughout is:

    a metric we don't have is EXCLUDED from the score,
    never counted as a zero.

Excluding it keeps the percentage honest (2 out of 2 available checks is
still "Strong"); counting it as zero would silently punish a company for a
data gap it has nothing to do with. Each result therefore carries both a
Score and the Max Score that was actually achievable.

See calculate_overall_score() for why that alone isn't enough, and what
MIN_CONFIDENCE_FOR_RATING protects against.
"""

# The minimum share of the scoring weight that must be backed by real data
# before a confident rating label is issued. 0.5 means at least half the
# analysis (by weight) has to be genuinely available; below that the stock
# is reported as "Insufficient Data" rather than handed a confident-looking
# score derived from one or two lucky signals.
MIN_CONFIDENCE_FOR_RATING = 0.5


def assess_technical(indicators):
    current_price = indicators.get("Current Price")
    ma20 = indicators.get("MA20")
    ma50 = indicators.get("MA50")
    trend = indicators.get("Trend")

    score = 0
    max_score = 0
    reasons = []

    # Each moving-average check only counts if we actually have that average.
    # A stock with under 50 days of history genuinely has no 50 DMA.
    if current_price is not None and ma20 is not None:
        max_score += 1
        if current_price > ma20:
            score += 1
            reasons.append("Price is above 20 DMA.")
        else:
            reasons.append("Price is below 20 DMA.")
    else:
        reasons.append("Not enough history for a 20 DMA.")

    if current_price is not None and ma50 is not None:
        max_score += 1
        if current_price > ma50:
            score += 1
            reasons.append("Price is above 50 DMA.")
        else:
            reasons.append("Price is below 50 DMA.")
    else:
        reasons.append("Not enough history for a 50 DMA.")

    if trend in ("Bullish", "Bearish", "Neutral"):
        max_score += 1
        if trend == "Bullish":
            score += 1
            reasons.append("Overall trend is bullish.")
        elif trend == "Bearish":
            reasons.append("Overall trend is bearish.")
        else:
            reasons.append("Overall trend is neutral.")
    else:
        reasons.append("Overall trend is unknown.")

    if max_score == 0:
        return {
            "Score": 0,
            "Max Score": 0,
            "Assessment": "Unknown",
            "Reasons": ["Not enough price history for technical analysis."],
        }

    percentage = score / max_score
    if percentage >= 1.0:
        assessment = "Strong"
    elif percentage >= 0.66:
        assessment = "Positive"
    elif percentage >= 0.33:
        assessment = "Weak"
    else:
        assessment = "Very Weak"

    return {
        "Score": score,
        "Max Score": max_score,
        "Assessment": assessment,
        "Reasons": reasons,
    }


def assess_momentum(indicators):
    rsi = indicators.get("RSI")
    macd = indicators.get("MACD")
    macd_signal = indicators.get("MACD Signal")

    score = 0
    max_score = 0
    reasons = []

    if rsi is not None:
        max_score += 1
        if 50 <= rsi < 60:
            score += 1
            reasons.append("RSI is in a healthy range.")
        elif 60 <= rsi < 70:
            score += 1
            reasons.append("RSI shows strong momentum but is getting high.")
        elif rsi >= 70:
            reasons.append("RSI is in the overbought range.")
        elif rsi < 30:
            reasons.append("RSI is in the oversold range.")
        else:
            reasons.append("RSI indicates weak or neutral momentum.")
    else:
        reasons.append("Not enough history to calculate RSI.")

    if macd is not None and macd_signal is not None:
        max_score += 1
        if macd > macd_signal:
            score += 1
            reasons.append("MACD is above its signal line.")
        else:
            reasons.append("MACD is below its signal line.")
    else:
        reasons.append("Not enough history to calculate MACD.")

    if max_score == 0:
        return {
            "Score": 0,
            "Max Score": 0,
            "Assessment": "Unknown",
            "Reasons": ["Not enough price history for momentum analysis."],
        }

    percentage = score / max_score
    if percentage >= 1.0:
        assessment = "Positive"
    elif percentage >= 0.5:
        assessment = "Mixed"
    else:
        assessment = "Weak"

    return {
        "Score": score,
        "Max Score": max_score,
        "Assessment": assessment,
        "Reasons": reasons,
    }


def assess_valuation(company_data):
    pe = company_data.get("PE Ratio")

    # A negative or zero P/E means the company is loss-making; that isn't
    # "cheap", it's simply not comparable on this metric, so it scores as
    # Unknown and drops out of the weighted total rather than as a 0/3.
    if pe is None or pe <= 0:
        return {
            "Score": 0,
            "Max Score": 0,
            "Assessment": "Unknown",
            "Reasons": ["P/E data is unavailable or not meaningful (negative earnings)."],
        }

    if pe <= 12:
        score, assessment, reason = 3, "Attractive", "P/E is relatively low."
    elif pe <= 20:
        score, assessment, reason = 2, "Reasonable", "P/E is in a reasonable range."
    elif pe <= 30:
        score, assessment, reason = 1, "Somewhat Expensive", "P/E is relatively high."
    else:
        score, assessment, reason = 0, "Expensive", "P/E is very high."

    return {
        "Score": score,
        "Max Score": 3,
        "Assessment": assessment,
        "Reasons": [reason],
    }


def assess_basic_fundamentals(company_data):
    eps = company_data.get("EPS")
    revenue_growth = company_data.get("Revenue Growth")
    earnings_growth = company_data.get("Earnings Growth")
    roe = company_data.get("ROE")

    score = 0
    max_score = 0
    reasons = []

    if eps is not None:
        max_score += 1
        if eps > 0:
            score += 1
            reasons.append("EPS is positive.")
        else:
            reasons.append("EPS is negative.")

    if revenue_growth is not None:
        max_score += 1
        if revenue_growth > 0:
            score += 1
            reasons.append("Revenue is growing.")
        else:
            reasons.append("Revenue growth is negative.")

    if earnings_growth is not None:
        max_score += 1
        if earnings_growth > 0:
            score += 1
            reasons.append("Earnings are growing.")
        else:
            reasons.append("Earnings growth is negative.")

    if roe is not None:
        max_score += 1
        roe_percent = roe * 100
        if roe_percent >= 15:
            score += 1
            reasons.append("ROE is strong.")
        elif roe_percent >= 10:
            reasons.append("ROE is moderate.")
        else:
            reasons.append("ROE is relatively low.")

    if max_score == 0:
        return {
            "Score": 0,
            "Max Score": 0,
            "Assessment": "Unknown",
            "Reasons": ["Fundamental data is unavailable."],
        }

    percentage = score / max_score

    if percentage >= 0.75:
        assessment = "Strong"
    elif percentage >= 0.50:
        assessment = "Moderate"
    elif percentage >= 0.25:
        assessment = "Weak"
    else:
        assessment = "Very Weak"

    return {
        "Score": score,
        "Max Score": max_score,
        "Assessment": assessment,
        "Reasons": reasons,
    }


def assess_price_position(company_data):
    current_price = company_data.get("Current Price")
    week_high = company_data.get("52 Week High")
    week_low = company_data.get("52 Week Low")

    if current_price is None or week_high is None or week_low is None:
        return {
            "Position": None,
            "Distance From High": None,
            "Distance From Low": None,
            "Assessment": "Unknown",
            "Reasons": ["52-week price data is unavailable."],
        }

    price_range = week_high - week_low
    position = 50 if price_range == 0 else ((current_price - week_low) / price_range) * 100

    # Guard against a zero high/low, which would otherwise divide by zero.
    distance_from_high = ((current_price - week_high) / week_high) * 100 if week_high else None
    distance_from_low = ((current_price - week_low) / week_low) * 100 if week_low else None

    if position >= 80:
        assessment = "Near 52-week high"
    elif position <= 20:
        assessment = "Near 52-week low"
    else:
        assessment = "Within 52-week range"

    reasons = [f"Price is {position:.1f}% through its 52-week range."]
    if distance_from_high is not None:
        reasons.append(f"Price is {abs(distance_from_high):.1f}% below the 52-week high.")
    if distance_from_low is not None:
        reasons.append(f"Price is {distance_from_low:.1f}% above the 52-week low.")

    return {
        "Position": position,
        "Distance From High": distance_from_high,
        "Distance From Low": distance_from_low,
        "Assessment": assessment,
        "Reasons": reasons,
    }


def calculate_overall_score(technical, momentum, valuation, fundamentals):
    """
    Combines the four assessments into a 0-10 score.

    Weights are re-normalised over whatever categories actually have data.
    If, say, valuation is Unknown (no P/E), its 20% is redistributed across
    the other three rather than dragging the score down as a zero. A stock
    with no usable data at all scores 0 and is labelled "Insufficient Data"
    instead of "Weak Setup" - those mean very different things to someone
    deciding whether to buy.

    Re-normalising alone is not safe, though. A newly-listed stock with no
    fundamentals and only 10 days of history can have exactly one usable
    signal - say, positive MACD - and re-normalising that single signal to
    100% would award it a confident 10/10 "Strong Setup". That is actively
    dangerous in a tool meant to inform real investment decisions.

    So the score also carries a CONFIDENCE: the share of the total weight
    that was actually available. Below MIN_CONFIDENCE_FOR_RATING the stock
    is labelled "Insufficient Data" no matter how well its few available
    signals scored, because the honest answer is "we don't know yet".
    """
    weights = {
        "technical": 0.30,
        "momentum": 0.20,
        "valuation": 0.20,
        "fundamentals": 0.30,
    }

    parts = {
        "technical": technical,
        "momentum": momentum,
        "valuation": valuation,
        "fundamentals": fundamentals,
    }

    weighted_total = 0.0
    total_weight = 0.0

    for key, result in parts.items():
        max_score = result.get("Max Score", 0)
        if not max_score:
            continue
        weighted_total += (result["Score"] / max_score) * weights[key]
        total_weight += weights[key]

    if total_weight == 0:
        return {
            "Score": 0.0,
            "Label": "Insufficient Data",
            "Confidence": 0.0,
            "Reasons": ["There isn't enough data to rate this stock yet."],
        }

    score = (weighted_total / total_weight) * 10
    confidence = round(total_weight, 2)

    if confidence < MIN_CONFIDENCE_FOR_RATING:
        missing = sorted(name for name, result in parts.items() if not result.get("Max Score"))
        return {
            "Score": round(score, 1),
            "Label": "Insufficient Data",
            "Confidence": confidence,
            "Reasons": [
                "There isn't enough data to rate this stock with confidence yet.",
                f"Missing: {', '.join(missing)}.",
                "Add more price history or wait for fundamentals to become available.",
            ],
        }

    if score >= 8.5:
        label = "Strong Setup"
    elif score >= 7.0:
        label = "Positive"
    elif score >= 5.5:
        label = "Mixed"
    elif score >= 4.0:
        label = "Caution"
    else:
        label = "Weak Setup"

    reasons = []

    if technical["Assessment"] == "Strong":
        reasons.append("The technical trend is strong.")
    elif technical["Assessment"] == "Positive":
        reasons.append("Technical indicators are mostly positive.")
    elif technical["Assessment"] in ("Weak", "Very Weak"):
        reasons.append("Technical indicators are weak.")

    if momentum["Assessment"] == "Positive":
        reasons.append("Momentum indicators are positive.")
    elif momentum["Assessment"] == "Mixed":
        reasons.append("Momentum indicators are mixed.")
    elif momentum["Assessment"] == "Weak":
        reasons.append("Momentum indicators are weak.")

    if valuation["Assessment"] == "Attractive":
        reasons.append("The stock appears attractively valued based on P/E.")
    elif valuation["Assessment"] == "Reasonable":
        reasons.append("The valuation appears reasonable based on P/E.")
    elif valuation["Assessment"] in ("Somewhat Expensive", "Expensive"):
        reasons.append("The stock appears relatively expensive based on P/E.")

    if fundamentals["Assessment"] == "Strong":
        reasons.append("Fundamental indicators are strong.")
    elif fundamentals["Assessment"] == "Moderate":
        reasons.append("Fundamental indicators are mixed.")
    elif fundamentals["Assessment"] in ("Weak", "Very Weak"):
        reasons.append("Fundamental indicators are weak.")

    # Be explicit when part of the picture is missing, so a high score built
    # on two categories isn't mistaken for a fully-informed one.
    missing = [name for name, result in parts.items() if not result.get("Max Score")]
    if missing:
        reasons.append(
            f"Note: {', '.join(sorted(missing))} data was unavailable and excluded from this score."
        )

    return {
        "Score": score,
        "Label": label,
        "Confidence": confidence,
        "Reasons": reasons,
    }


def generate_warnings(indicators, company_data):
    """Plain-language flags worth noticing. Silent about anything unknown."""
    warnings = []

    rsi = indicators.get("RSI")
    trend = indicators.get("Trend")
    macd = indicators.get("MACD")
    macd_signal = indicators.get("MACD Signal")
    pe = company_data.get("PE Ratio")
    debt_to_equity = company_data.get("Debt to Equity")

    if rsi is not None:
        if rsi >= 70:
            warnings.append("RSI is in the overbought range.")
        elif rsi >= 60:
            warnings.append("RSI shows strong momentum but is getting high.")
        elif rsi < 30:
            warnings.append("RSI is in the oversold range.")

    if trend == "Bearish":
        warnings.append("The current price trend is bearish.")

    if macd is not None and macd_signal is not None and macd < macd_signal:
        warnings.append("MACD momentum is currently negative.")

    if pe is not None and pe > 25:
        warnings.append("P/E is relatively high.")

    # yfinance reports debt-to-equity as a percentage (e.g. 150 = 1.5x), so
    # 150 is the conventional "highly leveraged" threshold here.
    if debt_to_equity is not None and debt_to_equity > 150:
        warnings.append("Debt levels are high relative to equity.")

    return warnings


def analyze_stock(indicators, company_data):
    technical = assess_technical(indicators)
    momentum = assess_momentum(indicators)
    valuation = assess_valuation(company_data)
    fundamentals = assess_basic_fundamentals(company_data)
    price_position = assess_price_position(company_data)
    warnings = generate_warnings(indicators, company_data)

    overall = calculate_overall_score(technical, momentum, valuation, fundamentals)

    return {
        "Technical": technical,
        "Momentum": momentum,
        "Valuation": valuation,
        "Fundamentals": fundamentals,
        "Price Position": price_position,
        "Overall": overall,
        "Warnings": warnings,
    }
