"""
Shared test fixtures.

The two rules every test in this project follows:

1. Never touch the real data/ directory.  Tests get a throwaway temp
   directory instead, so a test can't corrupt (or depend on) your real stocks.
2. Never touch the network.  Anything that would call Yahoo/Zerodha is
   replaced by a fake provider.
"""

import json

import numpy as np
import pandas as pd
import pytest

FULL_FUNDAMENTALS = {
    "Company": "TEST",
    "Current Price": 150.0,
    "PE Ratio": 18.0,
    "EPS": 8.0,
    "Revenue Growth": 0.12,
    "Earnings Growth": 0.10,
    "ROE": 0.20,
    "Debt to Equity": 40.0,
    "Market Cap": 500_000_000_000,
    "Dividend Yield": 1.5,
    "Sector": "Technology",
    "Industry": "Software",
    "52 Week High": 180.0,
    "52 Week Low": 110.0,
}


def make_price_frame(rows=120, start=100.0, drift=0.3, end="2026-08-24"):
    """
    A deterministic fake price history: a gentle upward drift plus a sine
    wave, so RSI/MACD/moving averages are all well-defined (a perfectly flat
    or perfectly straight line would hit special cases). Deterministic
    matters: a test that uses random data can pass today and fail tomorrow.
    """
    dates = pd.bdate_range(end=end, periods=rows)
    index = np.arange(rows)
    close = start + drift * index + 5 * np.sin(index / 5)
    return pd.DataFrame(
        {
            "Date": dates,
            "Open": close - 0.5,
            "High": close + 1.0,
            "Low": close - 1.0,
            "Close": close,
            "Volume": 1_000_000,
        }
    )


@pytest.fixture
def data_dir(tmp_path, monkeypatch):
    """
    An empty temporary data/ directory, with the application pointed at it.

    Three separate names need redirecting because Python's
    `from config import DATA_DIR` copies the reference at import time:
    config.py, stock_store.py and api/main.py each hold their own copy.
    (A sign the app would be easier to test if the path were passed in
    rather than imported - a good refactor to consider later.)
    """
    import config
    import stock_store
    from api import main as api_main

    directory = tmp_path / "data"
    directory.mkdir()

    monkeypatch.setattr(config, "DATA_DIR", directory)
    monkeypatch.setattr(stock_store, "DATA_DIR", directory)
    monkeypatch.setattr(api_main, "DATA_DIR", directory)

    # The API caches its stock list; start every test from a clean slate.
    api_main._stock_list_cache["signature"] = None
    api_main._stock_list_cache["value"] = None

    return directory


@pytest.fixture
def add_stock(data_dir):
    """
    Returns a function that writes a fake stock (CSV + info JSON) into the
    temp data directory.

        add_stock("AAA")                          # complete stock
        add_stock("BBB", fundamentals=None)       # price file only
        add_stock("CCC", rows=10)                 # too little history
    """

    def _add(symbol, rows=120, fundamentals="default", **frame_kwargs):
        make_price_frame(rows=rows, **frame_kwargs).to_csv(
            data_dir / f"{symbol}.csv", index=False
        )

        if fundamentals == "default":
            info = dict(FULL_FUNDAMENTALS, Company=symbol)
        else:
            info = fundamentals

        if info is not None:
            (data_dir / f"{symbol}_info.json").write_text(json.dumps(info), encoding="utf-8")

    return _add


@pytest.fixture
def client(data_dir):
    """A FastAPI test client bound to the temp data directory."""
    from fastapi.testclient import TestClient

    from api.main import app

    return TestClient(app)
