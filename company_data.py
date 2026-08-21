import os
import json
import yfinance as yf

# Same stocks we downloaded earlier
stocks = {
    "RELIANCE": "RELIANCE.NS",
    "TCS": "TCS.NS",
    "INFY": "INFY.NS",
    "HDFCBANK": "HDFCBANK.NS"
}

# Ensure the data folder exists
os.makedirs("data", exist_ok=True)

# Fetch company information
for company, ticker in stocks.items():

    print(f"\nFetching data for {company}...")

    stock = yf.Ticker(ticker)

    info = stock.info

    company_data = {

        "Company": company,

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

        "52 Week Low": info.get("fiftyTwoWeekLow")

    }

    filename = f"data/{company}_info.json"

    with open(filename, "w") as file:
        json.dump(company_data, file, indent=4)

    print(f"Saved {filename}")