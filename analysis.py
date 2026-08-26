"""
analysis.py - technical indicators computed from stored price history.

This is the provider-agnostic half of the app: it takes a DataFrame of
daily candles and returns numbers. It has no idea whether those candles
came from yfinance or Zerodha, and it must stay that way.

File loading is delegated to stock_store so paths, caching and malformed
-file handling live in exactly one place.
"""

import math

import pandas as pd

from stock_store import load_fundamentals, load_price_history

# Re-exported under their original names so existing imports keep working.
load_company_data = load_fundamentals
load_stock_data = load_price_history


def _clean(value):
    """
    Converts a pandas/numpy number into a plain Python float, turning NaN
    and infinity into None.

    This matters more than it looks. A stock with fewer than 50 rows of
    history has no 50-day moving average, so MA50 is NaN. Passing NaN
    through to the API produced literal `NaN` in the response body, which
    is not valid JSON - the browser's JSON.parse() throws and the whole
    stock detail page fails to load. Returning None (JSON `null`) instead
    lets the UI show "not enough history" for that one field and render
    everything else normally.
    """
    if value is None:
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if math.isnan(number) or math.isinf(number):
        return None
    return number


def calculate_indicators(df):
    """
    Adds MA20/MA50/RSI/MACD columns to `df` (in place) and returns a dict of
    the latest values.

    Any indicator that can't be computed from the available history comes
    back as None rather than NaN - see _clean above.
    """
    # 1. Moving averages. min_periods defaults to the window size, so these
    #    are NaN until enough rows exist - which is correct, and now
    #    surfaces as null instead of corrupting the response.
    df["MA20"] = df["Close"].rolling(window=20).mean()
    df["MA50"] = df["Close"].rolling(window=50).mean()

    # 2. RSI
    delta = df["Close"].diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)

    avg_gain = gain.rolling(window=14).mean()
    avg_loss = loss.rolling(window=14).mean()

    # A flat or purely-rising window makes avg_loss zero, and gain/0 is inf.
    # Guard it so RSI saturates at 100 instead of producing infinity.
    rs = avg_gain / avg_loss.replace(0, pd.NA)
    df["RSI"] = 100 - (100 / (1 + rs))
    df.loc[(avg_loss == 0) & (avg_gain > 0), "RSI"] = 100.0

    # 3. MACD
    ema12 = df["Close"].ewm(span=12, adjust=False).mean()
    ema26 = df["Close"].ewm(span=26, adjust=False).mean()

    df["MACD"] = ema12 - ema26
    df["MACD_Signal"] = df["MACD"].ewm(span=9, adjust=False).mean()

    latest = df.iloc[-1]

    current_price = _clean(latest["Close"])
    ma20 = _clean(latest["MA20"])
    ma50 = _clean(latest["MA50"])
    rsi = _clean(latest["RSI"])
    macd = _clean(latest["MACD"])
    macd_signal = _clean(latest["MACD_Signal"])

    # MACD trend is only meaningful when both values exist.
    if macd is None or macd_signal is None:
        macd_trend = "Unknown"
    elif macd > macd_signal:
        macd_trend = "Positive"
    else:
        macd_trend = "Negative"

    # Overall trend needs the price and BOTH moving averages. With less than
    # 50 days of history this is genuinely unknown - previously the NaN
    # comparisons silently returned False and it was reported as "Neutral",
    # which looked like a real signal when it wasn't.
    if current_price is None or ma20 is None or ma50 is None:
        trend = "Unknown"
    elif current_price > ma20 and current_price > ma50:
        trend = "Bullish"
    elif current_price < ma20 and current_price < ma50:
        trend = "Bearish"
    else:
        trend = "Neutral"

    return {
        "Current Price": current_price,
        "MA20": ma20,
        "MA50": ma50,
        "RSI": rsi,
        "MACD": macd,
        "MACD Signal": macd_signal,
        "MACD Trend": macd_trend,
        "Trend": trend,
    }


def _format_number(value, prefix="", suffix="", decimals=2):
    """Formats a value for the CLI report, or 'N/A' when it's missing."""
    if value is None:
        return "N/A"
    return f"{prefix}{value:.{decimals}f}{suffix}"


def display_results(stock_name, indicators, company_data, analysis):
    """Prints a plain-text report for one stock (used by the CLI below)."""
    print("\n" + "=" * 60)
    print(stock_name)
    print("=" * 60)

    print("\nTECHNICAL ANALYSIS")
    print(f"Current Price : {_format_number(indicators['Current Price'], prefix='Rs ')}")
    print(f"20 DMA        : {_format_number(indicators['MA20'], prefix='Rs ')}")
    print(f"50 DMA        : {_format_number(indicators['MA50'], prefix='Rs ')}")
    print(f"RSI           : {_format_number(indicators['RSI'])}")
    print(f"MACD          : {_format_number(indicators['MACD'])}")
    print(f"MACD Signal   : {_format_number(indicators['MACD Signal'])}")
    print(f"MACD Momentum : {indicators['MACD Trend']}")
    print(f"Trend         : {indicators['Trend']}")

    print("\nFUNDAMENTAL ANALYSIS")
    # .get() plus None-safe formatting throughout: a stock with partial
    # fundamentals must still print a full report.
    print(f"P/E Ratio      : {_format_number(company_data.get('PE Ratio'))}")
    print(f"EPS            : {_format_number(company_data.get('EPS'), prefix='Rs ')}")
    print(f"Dividend Yield : {_format_number(company_data.get('Dividend Yield'), suffix='%')}")

    revenue_growth = company_data.get("Revenue Growth")
    earnings_growth = company_data.get("Earnings Growth")
    roe = company_data.get("ROE")

    print(
        "Revenue Growth : "
        f"{_format_number(revenue_growth * 100 if revenue_growth is not None else None, suffix='%')}"
    )
    print(
        "Earnings Growth: "
        f"{_format_number(earnings_growth * 100 if earnings_growth is not None else None, suffix='%')}"
    )
    print(f"ROE            : {_format_number(roe * 100 if roe is not None else None, suffix='%')}")
    print(f"Debt/Equity    : {_format_number(company_data.get('Debt to Equity'))}")
    print(f"Sector         : {company_data.get('Sector') or 'N/A'}")
    print(f"52 Week High   : {_format_number(company_data.get('52 Week High'), prefix='Rs ')}")
    print(f"52 Week Low    : {_format_number(company_data.get('52 Week Low'), prefix='Rs ')}")

    print("\nASSESSMENT")
    print(f"Technical     : {analysis['Technical']['Assessment']}")
    print(f"Momentum      : {analysis['Momentum']['Assessment']}")
    print(f"Valuation     : {analysis['Valuation']['Assessment']}")
    print(
        f"Fundamentals  : {analysis['Fundamentals']['Assessment']} "
        f"{analysis['Fundamentals']['Score']} / {analysis['Fundamentals']['Max Score']}"
    )
    print(
        f"Overall       : {analysis['Overall']['Label']} "
        f"{analysis['Overall']['Score']:.1f}/10"
    )

    print("\nWHY THIS RATING?")
    for reason in analysis["Overall"]["Reasons"]:
        print(f"- {reason}")

    if analysis["Warnings"]:
        print("\nTHINGS TO WATCH")
        for warning in analysis["Warnings"]:
            print(f"- {warning}")


if __name__ == "__main__":
    # Only runs on `python analysis.py`, never on import - which is what
    # lets api/main.py reuse the functions above without triggering this.
    #
    # Stocks come from data/ (the same discovery the API uses), NOT from a
    # hardcoded list - a hardcoded one here would silently go stale every
    # time the universe changed.
    import argparse

    from scoring import analyze_stock
    from stock_store import discover_symbols, has_complete_data

    parser = argparse.ArgumentParser(description="Print an analysis report for stored stocks.")
    parser.add_argument(
        "symbols",
        nargs="*",
        help="Symbols to report on. Defaults to every stock in data/.",
    )
    args = parser.parse_args()

    selected = [symbol.upper() for symbol in args.symbols] or discover_symbols()

    if not selected:
        print("No stocks found in data/. Add one with: python manage_stocks.py add TCS")

    for stock in selected:
        if not has_complete_data(stock):
            print(f"\nSkipping {stock}: missing price history or fundamentals.")
            continue

        try:
            df = load_stock_data(stock)
            indicators = calculate_indicators(df)
            company_data = load_company_data(stock)
            analysis = analyze_stock(indicators, company_data)
            display_results(stock, indicators, company_data, analysis)
        except Exception as error:
            # One unreadable stock must not stop the rest of the report.
            print(f"\nFAILED to analyse {stock}: {error}")
