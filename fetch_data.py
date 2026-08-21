import os
import yfinance as yf

stocks = {
    "RELIANCE": "RELIANCE.NS",
    "TCS": "TCS.NS",
    "INFY": "INFY.NS",
    "HDFCBANK": "HDFCBANK.NS"
}

os.makedirs("data", exist_ok=True)

for company, ticker in stocks.items():

    print(f"\nDownloading {company}...")

    df = yf.download(
        ticker,
        period="1y",
        auto_adjust=True,
        progress=False
    )

    # Flatten MultiIndex columns
    df.columns = df.columns.droplevel(1)

    # Convert Date index into a normal column
    df = df.reset_index()

    print(df.head())          # <-- Temporary debugging

    df.to_csv(f"data/{company}.csv", index=False)

    print(f"Saved {company}.csv")