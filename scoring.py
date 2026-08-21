def assess_technical(indicators):

    current_price = indicators["Current Price"]
    ma20 = indicators["MA20"]
    ma50 = indicators["MA50"]
    trend = indicators["Trend"]

    score = 0
    reasons = []

    if current_price > ma20:
        score += 1
        reasons.append("Price is above 20 DMA.")
    else:
        reasons.append("Price is below 20 DMA.")

    if current_price > ma50:
        score += 1
        reasons.append("Price is above 50 DMA.")
    else:
        reasons.append("Price is below 50 DMA.")

    if trend == "Bullish":
        score += 1
        reasons.append("Overall trend is bullish.")

    elif trend == "Bearish":
        reasons.append("Overall trend is bearish.")

    else:
        reasons.append("Overall trend is neutral.")

    if score == 3:
        assessment = "Strong"

    elif score == 2:
        assessment = "Positive"

    elif score == 1:
        assessment = "Weak"

    else:
        assessment = "Very Weak"

    return {
        "Score": score,
        "Max Score": 3,
        "Assessment": assessment,
        "Reasons": reasons
    }

def assess_momentum(indicators):

    rsi = indicators["RSI"]
    macd = indicators["MACD"]
    macd_signal = indicators["MACD Signal"]

    score = 0
    reasons = []

    # RSI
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

    # MACD
    if macd > macd_signal:
        score += 1
        reasons.append("MACD is above its signal line.")

    else:
        reasons.append("MACD is below its signal line.")

    # Overall momentum assessment
    if score == 2:
        assessment = "Positive"

    elif score == 1:
        assessment = "Mixed"

    else:
        assessment = "Weak"

    return {
        "Score": score,
        "Max Score": 2,
        "Assessment": assessment,
        "Reasons": reasons
    }

def assess_valuation(company_data):

    pe = company_data.get("PE Ratio")

    if pe is None or pe <= 0:
        return {
            "Score": 0,
            "Max Score": 3,
            "Assessment": "Unknown",
            "Reasons": ["P/E data is unavailable or invalid"]
        }

    if pe <= 12:

        score = 3
        assessment = "Attractive"
        reason = "P/E is relatively low."

    elif pe <= 20:

        score = 2
        assessment = "Reasonable"
        reason = "P/E is in a reasonable range."

    elif pe <= 30:

        score = 1
        assessment = "Somewhat Expensive"
        reason = "P/E is relatively high."

    else:

        score = 0
        assessment = "Expensive"
        reason = "P/E is very high."

    return {
        "Score": score,
        "Max Score": 3,
        "Assessment": assessment,
        "Reasons": [reason]
    }

def assess_basic_fundamentals(company_data):

    eps = company_data.get("EPS")
    revenue_growth = company_data.get("Revenue Growth")
    earnings_growth = company_data.get("Earnings Growth")
    roe = company_data.get("ROE")

    score = 0
    max_score = 0
    reasons = []

    # EPS
    if eps is not None:
        max_score += 1

        if eps > 0:
            score += 1
            reasons.append("EPS is positive")
        else:
            reasons.append("EPS is negative")

    # Revenue growth
    if revenue_growth is not None:
        max_score += 1

        if revenue_growth > 0:
            score += 1
            reasons.append("Revenue is growing")
        else:
            reasons.append("Revenue growth is negative")

    # Earnings growth
    if earnings_growth is not None:
        max_score += 1

        if earnings_growth > 0:
            score += 1
            reasons.append("Earnings are growing")
        else:
            reasons.append("Earnings growth is negative")

    # ROE
    if roe is not None:
        max_score += 1

        roe_percent = roe * 100

        if roe_percent >= 15:
            score += 1
            reasons.append("ROE is strong")
        elif roe_percent >= 10:
            reasons.append("ROE is moderate")
        else:
            reasons.append("ROE is relatively low")

    # No data available
    if max_score == 0:
        return {
            "Score": 0,
            "Max Score": 0,
            "Assessment": "Unknown",
            "Reasons": ["Fundamental data is unavailable"]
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
        "Reasons": reasons
    }

def assess_price_position(company_data):

    current_price = company_data["Current Price"]
    week_high = company_data["52 Week High"]
    week_low = company_data["52 Week Low"]

    # Check that all required values exist
    if current_price is None or week_high is None or week_low is None:
        return {
            "Position": None,
            "Distance From High": None,
            "Distance From Low": None,
            "Assessment": "Unknown",
            "Reasons": ["52-week price data is unavailable"]
        }

    # Calculate position within the 52-week range
    price_range = week_high - week_low

    if price_range == 0:
        position = 50
    else:
        position = ((current_price - week_low) / price_range) * 100

    # Distance from high and low
    distance_from_high = ((current_price - week_high) / week_high) * 100

    distance_from_low = ((current_price - week_low) / week_low) * 100

    # Interpretation
    if position >= 80:
        assessment = "Near 52-week high"
    elif position <= 20:
        assessment = "Near 52-week low"
    else:
        assessment = "Within 52-week range"

    reasons = [
        f"Price is {position:.1f}% through its 52-week range",
        f"Price is {abs(distance_from_high):.1f}% below the 52-week high",
        f"Price is {distance_from_low:.1f}% above the 52-week low"
    ]

    return {
        "Position": position,
        "Distance From High": distance_from_high,
        "Distance From Low": distance_from_low,
        "Assessment": assessment,
        "Reasons": reasons
    }


def calculate_overall_score(technical, momentum, valuation, fundamentals):

    technical_max = 3
    momentum_max = 2
    valuation_max = 3

    technical_percent = technical["Score"] / technical_max
    momentum_percent = momentum["Score"] / momentum_max
    valuation_percent = valuation["Score"] / valuation_max

    if fundamentals["Max Score"] > 0:
        fundamentals_percent = (
            fundamentals["Score"] /
            fundamentals["Max Score"]
        )
    else:
        fundamentals_percent = 0

    technical_weight = 0.30
    momentum_weight = 0.20
    valuation_weight = 0.20
    fundamentals_weight = 0.30

    overall_percent = (
        technical_percent * technical_weight
        + momentum_percent * momentum_weight
        + valuation_percent * valuation_weight
        + fundamentals_percent * fundamentals_weight
    )

    score = overall_percent * 10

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

    # Technical
    if technical["Assessment"] == "Strong":
        reasons.append("The technical trend is strong.")

    elif technical["Assessment"] == "Positive":
        reasons.append("Technical indicators are mostly positive.")

    elif technical["Assessment"] in ["Weak", "Very Weak"]:
        reasons.append("Technical indicators are weak.")

    # Momentum
    if momentum["Assessment"] == "Positive":
        reasons.append("Momentum indicators are positive.")

    elif momentum["Assessment"] == "Mixed":
        reasons.append("Momentum indicators are mixed.")

    elif momentum["Assessment"] == "Weak":
        reasons.append("Momentum indicators are weak.")

    # Valuation
    if valuation["Assessment"] == "Attractive":
        reasons.append("The stock appears attractively valued based on P/E.")

    elif valuation["Assessment"] == "Reasonable":
        reasons.append("The valuation appears reasonable based on P/E.")

    elif valuation["Assessment"] in ["Somewhat Expensive", "Expensive"]:
        reasons.append("The stock appears relatively expensive based on P/E.")

    # Fundamentals
    if fundamentals["Assessment"] == "Strong":
        reasons.append("Fundamental indicators are strong.")

    elif fundamentals["Assessment"] == "Moderate":
        reasons.append("Fundamental indicators are mixed.")

    elif fundamentals["Assessment"] in ["Weak", "Very Weak"]:
        reasons.append("Fundamental indicators are weak.")
    return {
        "Score": score,
        "Label": label,
        "Reasons": reasons
    }




def analyze_stock(indicators, company_data):

    technical = assess_technical(indicators)

    momentum = assess_momentum(indicators)

    valuation = assess_valuation(company_data)

    fundamentals = assess_basic_fundamentals(company_data)

    price_position = assess_price_position(company_data)

    warnings = generate_warnings(
        indicators,
        company_data
    )

    overall = calculate_overall_score(
        technical,
        momentum,
        valuation,
        fundamentals
    )

    return {
        "Technical": technical,
        "Momentum": momentum,
        "Valuation": valuation,
        "Fundamentals": fundamentals,
        "Price Position": price_position,
        "Overall": overall,
        "Warnings": warnings
    }
   

def generate_warnings(indicators, company_data):

    warnings = []

    rsi = indicators["RSI"]
    trend = indicators["Trend"]
    macd = indicators["MACD"]
    macd_signal = indicators["MACD Signal"]

    pe = company_data["PE Ratio"]

    # RSI warnings
    if rsi >= 70:
        warnings.append("RSI is in the overbought range.")

    elif rsi >= 60:
        warnings.append("RSI shows strong momentum but is getting high.")

    elif rsi < 30:
        warnings.append("RSI is in the oversold range.")

    # Trend
    if trend == "Bearish":
        warnings.append("The current price trend is bearish.")

    # MACD
    if macd < macd_signal:
        warnings.append("MACD momentum is currently negative.")

    # P/E
    if pe is not None and pe > 25:
        warnings.append("P/E is relatively high.")

    return warnings










