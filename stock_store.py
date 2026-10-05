"""
stock_store.py - the single gateway to everything stored in data/.

Every read and write of a stock's files goes through here. That gives us
one place to handle the things that used to be scattered (or missing):

  * Paths anchored to the repo root, not the caller's working directory.
  * Atomic writes, so an interrupted fetch can't leave a half-written CSV
    that breaks the API on the next request.
  * Caching keyed on file mtime+size, so repeated reads of unchanged files
    are free - this is what lets /api/stocks stay fast as the universe
    grows from 15 stocks to hundreds or thousands.
  * A cheap "just the latest close" read that does NOT parse the whole CSV.

WHY NO DATABASE
---------------
The access pattern here is "read one stock's file, occasionally rewrite it
wholesale". There are no joins, no concurrent writers, no partial updates,
and no queries across stocks that aren't satisfied by a directory listing
plus a small cached summary. Files handle that well; the caching below is
what a database's buffer pool would have given us. If the app ever needs
cross-stock querying (screeners, ranking thousands of stocks by computed
metrics), that's the point to revisit - see README.
"""

import csv
import json
import os
import tempfile
from functools import lru_cache

import pandas as pd

from config import DATA_DIR, fundamentals_path, price_history_path

# The fields company fundamentals are stored with. Kept here (rather than in
# a provider) because it's the ON-DISK contract that both the providers and
# the analysis engine agree on.
FUNDAMENTAL_FIELDS = [
    "Company",
    "Current Price",
    "PE Ratio",
    "EPS",
    "Revenue Growth",
    "Earnings Growth",
    "ROE",
    "Debt to Equity",
    "Market Cap",
    "Dividend Yield",
    "Sector",
    "Industry",
    "52 Week High",
    "52 Week Low",
]

# Rolling windows the analysis engine uses. A stock with fewer rows than the
# largest of these can still be loaded, but some indicators will be blank -
# see has_sufficient_history().
MIN_ROWS_FOR_FULL_ANALYSIS = 50


class DataFileError(Exception):
    """A stock's stored data is missing, unreadable or malformed."""


# ---------------------------------------------------------------------------
# Discovery
# ---------------------------------------------------------------------------
def discover_symbols():
    """
    Every symbol we have price history for, sorted.

    This directory listing IS the stock universe - there is no hardcoded
    list anywhere in the application. Dropping a valid CSV + info.json pair
    into data/ is all it takes to add a stock.
    """
    if not DATA_DIR.exists():
        return []
    return sorted(path.stem.upper() for path in DATA_DIR.glob("*.csv"))


def has_price_history(symbol):
    return price_history_path(symbol).exists()


def has_fundamentals(symbol):
    return fundamentals_path(symbol).exists()


def has_complete_data(symbol):
    """A stock is only servable if BOTH files exist."""
    return has_price_history(symbol) and has_fundamentals(symbol)


def _file_stamp(path):
    """
    (mtime_ns, size) - the cache key component that makes a cached value
    invalid the moment the underlying file changes on disk. Returns None if
    the file is gone.
    """
    try:
        stat = path.stat()
    except OSError:
        return None
    return (stat.st_mtime_ns, stat.st_size)


# ---------------------------------------------------------------------------
# Reading price history
# ---------------------------------------------------------------------------
@lru_cache(maxsize=256)
def _parse_price_history(path_str, _stamp):
    """
    Parses one CSV into a cleaned DataFrame.

    `_stamp` is unused inside the function but is part of the cache key:
    when a file is rewritten its (mtime, size) changes, which misses the
    cache and forces a fresh parse. maxsize bounds memory so a universe of
    thousands of stocks can't cache them all into RAM at once.
    """
    try:
        df = pd.read_csv(path_str)
    except (pd.errors.EmptyDataError, pd.errors.ParserError, UnicodeDecodeError) as error:
        # A zero-byte or corrupted file is a data problem, not a crash.
        # Translating here means every caller only has to know about our
        # own DataFileError, not pandas' internal exception types.
        raise DataFileError(f"{path_str} could not be parsed: {error}") from error

    required = {"Date", "Close"}
    missing = required - set(df.columns)
    if missing:
        raise DataFileError(f"{path_str} is missing required column(s): {', '.join(sorted(missing))}")

    df["Date"] = pd.to_datetime(df["Date"], errors="coerce")

    for column in ["Open", "High", "Low", "Close", "Volume"]:
        if column in df.columns:
            df[column] = pd.to_numeric(df[column], errors="coerce")

    # A row with no date or no close price is unusable for both charting and
    # indicators, so drop it rather than letting NaN propagate into scores.
    df = df.dropna(subset=["Date", "Close"]).sort_values("Date").reset_index(drop=True)

    if df.empty:
        raise DataFileError(f"{path_str} contains no usable rows.")

    return df


def load_price_history(symbol):
    """
    Returns a cleaned DataFrame of daily candles for `symbol`.

    Always returns a COPY: calculate_indicators() mutates the frame it's
    given (adding MA/RSI/MACD columns), and handing out the cached object
    would let one request corrupt the next one's data.
    """
    path = price_history_path(symbol)
    stamp = _file_stamp(path)
    if stamp is None:
        raise FileNotFoundError(f"No price history file for '{symbol}'.")

    return _parse_price_history(str(path), stamp).copy()


def has_sufficient_history(symbol):
    """True if there are enough rows for the 50-day moving average."""
    try:
        return len(load_price_history(symbol)) >= MIN_ROWS_FOR_FULL_ANALYSIS
    except (FileNotFoundError, DataFileError):
        return False


@lru_cache(maxsize=4096)
def _read_latest_close(path_str, _stamp):
    """
    The most recent closing price, WITHOUT parsing the whole file.

    /api/stocks needs one number per stock. Running a full pandas parse over
    every CSV to get it is O(total rows) per request - fine for 15 stocks,
    ruinous for a few thousand. This seeks to the end of the file and reads
    only the last line instead, which is O(1) per stock.

    Returns None (never raises) if anything about the file is unexpected -
    callers treat a missing price as "unavailable", not as a hard error, and
    the caller falls back to the full parse when it matters.
    """
    try:
        with open(path_str, "r", encoding="utf-8", newline="") as file:
            header_line = file.readline()
            if not header_line:
                return None

            header = next(csv.reader([header_line]), None)
            if not header or "Close" not in header:
                return None
            close_index = header.index("Close")

            # Read a chunk from the end of the file - big enough to contain
            # the final row for any plausible CSV width.
            file.seek(0, os.SEEK_END)
            file_size = file.tell()
            read_size = min(8192, file_size)
            file.seek(file_size - read_size)
            tail = file.read()

        lines = [line for line in tail.splitlines() if line.strip()]
        if not lines:
            return None

        # Walk backwards: the very last line is usually the newest row, but
        # skip any trailing junk that doesn't parse into a valid number.
        for line in reversed(lines):
            row = next(csv.reader([line]), None)
            if not row or len(row) <= close_index:
                continue
            try:
                return float(row[close_index])
            except ValueError:
                continue

        return None
    except OSError:
        return None


@lru_cache(maxsize=4096)
def _has_price_columns(path_str, _stamp):
    """Reads only the header row to check the file is shaped like price data."""
    try:
        with open(path_str, "r", encoding="utf-8", newline="") as file:
            header_line = file.readline()
    except OSError:
        return False

    header = next(csv.reader([header_line]), None)
    return bool(header) and "Date" in header and "Close" in header


def is_price_file_valid(symbol):
    """
    Cheap structural check: does this CSV even have Date and Close columns?

    Used by the listing endpoint to skip files that are obviously not price
    data, without paying for a full parse of every stock. It catches the
    "wrong file dropped into data/" case, which would otherwise show up as a
    priceless ghost entry in the UI that 422s when clicked.
    """
    path = price_history_path(symbol)
    stamp = _file_stamp(path)
    if stamp is None:
        return False
    return _has_price_columns(str(path), stamp)


def latest_close(symbol):
    """
    Most recent close for `symbol`, or None if unavailable.

    Tries the cheap tail-read first and only falls back to a full parse if
    that can't make sense of the file - so the common case stays O(1) while
    an oddly-formatted file still gets a correct answer.
    """
    path = price_history_path(symbol)
    stamp = _file_stamp(path)
    if stamp is None:
        return None

    price = _read_latest_close(str(path), stamp)
    if price is not None:
        return round(price, 2)

    try:
        df = load_price_history(symbol)
    except (FileNotFoundError, DataFileError):
        return None

    try:
        return round(float(df.iloc[-1]["Close"]), 2)
    except (KeyError, IndexError, ValueError, TypeError):
        return None


# ---------------------------------------------------------------------------
# Reading fundamentals
# ---------------------------------------------------------------------------
@lru_cache(maxsize=4096)
def _parse_fundamentals(path_str, _stamp):
    with open(path_str, "r", encoding="utf-8") as file:
        data = json.load(file)

    if not isinstance(data, dict):
        raise DataFileError(f"{path_str} does not contain a JSON object.")

    return data


def load_fundamentals(symbol):
    """
    Returns the stored fundamentals dict for `symbol`.

    Raises FileNotFoundError if absent, DataFileError if unreadable. Callers
    are expected to handle both - a single corrupt file must never take down
    the whole listing.
    """
    path = fundamentals_path(symbol)
    stamp = _file_stamp(path)
    if stamp is None:
        raise FileNotFoundError(f"No fundamentals file for '{symbol}'.")

    try:
        # Returned directly (not copied): callers only read from it, and the
        # dict is rebuilt from disk whenever the file changes.
        return _parse_fundamentals(str(path), stamp)
    except json.JSONDecodeError as error:
        raise DataFileError(f"{path} is not valid JSON: {error}") from error


# ---------------------------------------------------------------------------
# Writing
# ---------------------------------------------------------------------------
def _atomic_write(path, write_callback):
    """
    Writes via a temp file + rename, so readers only ever see a complete
    file. Without this, a fetch interrupted halfway (Ctrl-C, network drop,
    power cut) would leave a truncated CSV that breaks every later request.
    """
    path.parent.mkdir(parents=True, exist_ok=True)

    fd, temp_path = tempfile.mkstemp(dir=str(path.parent), suffix=".tmp")
    os.close(fd)

    try:
        write_callback(temp_path)
        os.replace(temp_path, path)  # Atomic on both POSIX and Windows.
    except Exception:
        try:
            os.unlink(temp_path)
        except OSError:
            pass
        raise


def save_price_history(symbol, df):
    """Writes data/{SYMBOL}.csv atomically. Returns the path."""
    path = price_history_path(symbol)
    _atomic_write(path, lambda temp: df.to_csv(temp, index=False))
    return path


def save_fundamentals(symbol, data):
    """Writes data/{SYMBOL}_info.json atomically. Returns the path."""
    path = fundamentals_path(symbol)

    def write(temp_path):
        with open(temp_path, "w", encoding="utf-8") as file:
            json.dump(data, file, indent=4)

    _atomic_write(path, write)
    return path
