import pandas as pd
import json

from scoring import analyze_stock

def load_company_data(stock_name):
    """
    Load company fundamentals from JSON.
    """

    with open(f"data/{stock_name}_info.json", "r") as file:
        data = json.load(file)

    return data

def load_stock_data(stock_name):
    """Load stock data from CSV and prepare it."""
    df = pd.read_csv(f"data/{stock_name}.csv")

    df["Date"] = pd.to_datetime(df["Date"])

    numeric_columns = ["Open", "High", "Low", "Close", "Volume"]

    for col in numeric_columns:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    df = df.dropna(subset=["Close"])

    df = df.sort_values("Date")

    return df


def calculate_indicators(df):
    """Calculate technical indicators."""
    # 1. Moving Averages
    df["MA20"] = df["Close"].rolling(window=20).mean()
    df["MA50"] = df["Close"].rolling(window=50).mean()

    # 2. RSI Calculation
    delta = df["Close"].diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)

    avg_gain = gain.rolling(window=14).mean()
    avg_loss = loss.rolling(window=14).mean()

    rs = avg_gain / avg_loss
    df["RSI"] = 100 - (100 / (1 + rs))

    # --- STEP 1: MACD Calculation ---
    ema12 = df["Close"].ewm(span=12, adjust=False).mean()
    ema26 = df["Close"].ewm(span=26, adjust=False).mean()

    df["MACD"] = ema12 - ema26
    df["MACD_Signal"] = df["MACD"].ewm(span=9, adjust=False).mean()
    # ---------------------------------

    latest = df.iloc[-1]
    current_price = latest["Close"]
    rsi = latest["RSI"]

    # --- STEP 2: Extract Latest MACD Values ---
    macd = latest["MACD"]
    macd_signal = latest["MACD_Signal"]

    # --- STEP 3: Interpret MACD Trend ---
    if macd > macd_signal:
        macd_trend = "Positive"
    else:
        macd_trend = "Negative"

    # Overall MA Trend Logic
    if current_price > latest["MA20"] and current_price > latest["MA50"]:
        trend = "Bullish"
    elif current_price < latest["MA20"] and current_price < latest["MA50"]:
        trend = "Bearish"
    else:
        trend = "Neutral"

    # --- STEP 4: Return Values ---
    return {
        "Current Price": current_price,
        "MA20": latest["MA20"],
        "MA50": latest["MA50"],
        "RSI": rsi,
        "MACD": macd,
        "MACD Signal": macd_signal,
        "MACD Trend": macd_trend,
        "Trend": trend,
    }


def display_results(stock_name, indicators, company_data, analysis):

    print("\n" + "=" * 60)
    print(stock_name)
    print("=" * 60)

    print("\nTECHNICAL ANALYSIS")

    print(f"Current Price : ₹{indicators['Current Price']:.2f}")
    print(f"20 DMA        : ₹{indicators['MA20']:.2f}")
    print(f"50 DMA        : ₹{indicators['MA50']:.2f}")
    print(f"RSI           : {indicators['RSI']:.2f}")
    print(f"MACD          : {indicators['MACD']:.2f}")
    print(f"MACD Signal   : {indicators['MACD Signal']:.2f}")
    print(f"MACD Momentum : {indicators['MACD Trend']}")
    print(f"Trend         : {indicators['Trend']}")

    print("\nFUNDAMENTAL ANALYSIS")

    print(f"P/E Ratio      : {company_data['PE Ratio']:.2f}")
    print(f"EPS            : ₹{company_data['EPS']:.2f}")
    print(f"Dividend Yield : {company_data['Dividend Yield']:.2f}%")

    print(
    f"Revenue Growth : "
    f"{company_data['Revenue Growth'] * 100:.2f}%"
    )

    print(
        f"Earnings Growth: "
        f"{company_data['Earnings Growth'] * 100:.2f}%"
    )

    if company_data["ROE"] is not None:
        print(
            f"ROE            : "
            f"{company_data['ROE'] * 100:.2f}%"
        )
    else:
        print("ROE            : N/A")

    if company_data["Debt to Equity"] is not None:
        print(
            f"Debt/Equity    : "
            f"{company_data['Debt to Equity']:.2f}"
        )
    else:
        print("Debt/Equity    : N/A")

    

    print(f"Sector         : {company_data['Sector']}")
    print(f"52 Week High   : ₹{company_data['52 Week High']:.2f}")
    print(f"52 Week Low    : ₹{company_data['52 Week Low']:.2f}")

    print("\nASSESSMENT")

    print(f"Technical     : {analysis['Technical']['Assessment']}")
    print(f"Momentum      : {analysis['Momentum']['Assessment']}")
    print(f"Valuation     : {analysis['Valuation']['Assessment']}")
    print(
        f"Fundamentals  : "
        f"{analysis['Fundamentals']['Assessment']} "
        f"{analysis['Fundamentals']['Score']} / "
        f"{analysis['Fundamentals']['Max Score']}"
    )

    print(
        f"Overall       : "
        f"{analysis['Overall']['Label']} "
        f"{analysis['Overall']['Score']:.1f}/10"
    )

    print("\nWHY THIS RATING?")

    for reason in analysis["Overall"]["Reasons"]:
        print(f"• {reason}")

    print("\nKEY DETAILS")

    print(
        f"• RSI: {indicators['RSI']:.2f} "
        f"({analysis['Momentum']['Assessment']} momentum)"
    )

    print(
        f"• P/E: {company_data['PE Ratio']:.2f} "
        f"({analysis['Valuation']['Assessment']})"
    )

    print(f"• Trend: {indicators['Trend']}")

    if analysis["Warnings"]:

        print("\nTHINGS TO WATCH")

        for warning in analysis["Warnings"]:
            print(f"• {warning}")

if __name__ == "__main__":
    # This block only runs when you execute `python analysis.py` directly.
    # It does NOT run when another file (like the FastAPI app) imports
    # functions from this module - which is what lets api/main.py reuse
    # load_stock_data / load_company_data / calculate_indicators without
    # re-running this whole demo loop on every server start.
    stocks = ["RELIANCE", "TCS", "INFY", "HDFCBANK"]

    for stock in stocks:

        df = load_stock_data(stock)

        indicators = calculate_indicators(df)

        company_data = load_company_data(stock)

        analysis = analyze_stock(
            indicators,
            company_data
        )

        display_results(
            stock,
            indicators,
            company_data,
            analysis
        )





