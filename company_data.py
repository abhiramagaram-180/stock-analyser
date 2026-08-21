import os
import json
import yfinance as yf

from stock_registry import resolve_ticker, discover_known_symbols


def fetch_company_info(symbol, ticker=None):
    """
    Fetches fundamentals for `symbol` from yfinance and saves them to
    data/{symbol}_info.json, overwriting any existing file.

    Same fetch/build-dict/save logic as the original company_data.py
    script's loop body - parameterized so it can be called for any
    symbol instead of only running inline for a hardcoded dict.
    """
    if ticker is None:
        ticker = resolve_ticker(symbol)

    os.makedirs("data", exist_ok=True)

    symbol = symbol.upper()
    stock = yf.Ticker(ticker)
    info = stock.info

    company_data = {
        "Company": symbol,
        "Current Price": info.get("currentPrice"),
        "PE Ratio": info.get("trailingPE"),
        "EPS": info.get("trailingEps"),
        "Revenue Growth": info.get("revenueGrowth"),
        "Earnings Growth": info.get("earningsGrowth"),
        "ROE": info.get("returnOnEquity"),
        "Debt to Equity": info.get("debtToEquity"),
        "Market Cap": info.get("marketCap"),
        "Dividend Yield": info.get("dividendYield"),
        "Sector": info.get("sector"),
        "Industry": info.get("industry"),
        "52 Week High": info.get("fiftyTwoWeekHigh"),
        "52 Week Low": info.get("fiftyTwoWeekLow"),
    }

    filename = f"data/{symbol}_info.json"
    with open(filename, "w") as file:
        json.dump(company_data, file, indent=4)

    return filename


if __name__ == "__main__":
    # Same principle as fetch_data.py: running this directly refreshes
    # fundamentals for every stock we already track (discovered from
    # data/), not a hardcoded list. Use manage_stocks.py to add a new one.
    symbols = discover_known_symbols()

    if not symbols:
        print("No existing stocks found in data/ - nothing to fetch.")

    for symbol in symbols:
        print(f"\nFetching data for {symbol}...")
        try:
            fetch_company_info(symbol)
            print(f"Saved data/{symbol}_info.json")
        except Exception as error:
            print(f"FAILED to fetch {symbol}: {error}")
