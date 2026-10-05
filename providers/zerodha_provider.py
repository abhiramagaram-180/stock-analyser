"""
providers/zerodha_provider.py - the INTENDED production market-data provider.

STATUS: written against the published Kite Connect v3 API, but NEVER RUN
against a live account, because no credentials exist yet. Treat it as
"ready to try", not "verified working". Nothing in this file executes
unless MARKET_DATA_PROVIDER=zerodha is set explicitly, so it cannot affect
the currently working yfinance setup.

WHAT ZERODHA GIVES US
---------------------
  - Daily historical candles  -> GET /instruments/historical/:token/:interval
  - Live/last-traded prices   -> GET /quote, /quote/ohlc, /quote/ltp
  - The NSE instrument dump   -> GET /instruments (symbol -> instrument_token)

WHAT ZERODHA DOES *NOT* GIVE US
-------------------------------
Fundamentals. There is no P/E, EPS, ROE, sector, market cap or 52-week
high/low anywhere in Kite Connect - it is a trading API, not a research
data feed. That is why FundamentalsProvider is a separate interface and
stays on yfinance permanently. This file implements price data only.

THREE THINGS THAT MAKE THIS AWKWARD (and how this file handles them)
--------------------------------------------------------------------
1. Access tokens expire at 6 AM IST every single day - a SEBI regulatory
   requirement, not a setting. There is no way to get a non-expiring token,
   so a fully unattended daily refresh is impossible: a human must complete
   an interactive browser login each day. `zerodha_login.py` does that in
   one command and caches the token; this file just reads the cache.

2. Historical data is addressed by NUMERIC instrument_token, not by symbol.
   Translating "TCS" -> 2953217 requires downloading the full NSE
   instrument list (a few thousand rows). That is cached to disk for a day
   rather than re-fetched per stock.

3. Rate limits are low: 3 requests/second for historical data, 1/second for
   quotes. `_throttle()` spaces requests out so a bulk `update-all` across
   hundreds of stocks doesn't get rejected.
"""

import json
import time
from datetime import datetime, timedelta

import pandas as pd

from .base import (
    PRICE_HISTORY_COLUMNS,
    MarketDataProvider,
    ProviderError,
    ProviderNotConfigured,
    SymbolNotFound,
)

# Kite's documented rate limit for the historical endpoint is 3 req/sec.
# We deliberately go a little slower than the ceiling to leave headroom.
_HISTORICAL_MIN_INTERVAL_SECONDS = 0.4

# The NSE instrument dump changes at most once a day (new listings etc.),
# so re-downloading it more often than that is pure waste.
_INSTRUMENTS_CACHE_MAX_AGE_SECONDS = 24 * 60 * 60


class ZerodhaProvider(MarketDataProvider):
    """
    Daily price history from Zerodha Kite Connect.

    Constructing this is always safe - it never touches the network or
    validates credentials in __init__. Everything that can fail because of
    missing configuration happens in ensure_ready(), so the app can list
    and describe this provider on a machine with no Zerodha access at all.
    """

    name = "zerodha"
    display_name = "Zerodha Kite Connect"

    def __init__(self, api_key=None, access_token=None, token_cache_path=None,
                 instruments_cache_path=None):
        # Imported lazily inside methods (not at module import time) so that
        # `kiteconnect` is only needed by people who actually use Zerodha.
        # It is intentionally NOT in requirements.txt - see README.
        from config import (
            ZERODHA_ACCESS_TOKEN,
            ZERODHA_API_KEY,
            ZERODHA_INSTRUMENTS_CACHE_PATH,
            ZERODHA_TOKEN_CACHE_PATH,
        )

        self._api_key = api_key or ZERODHA_API_KEY
        self._explicit_access_token = access_token or ZERODHA_ACCESS_TOKEN
        self._token_cache_path = token_cache_path or ZERODHA_TOKEN_CACHE_PATH
        self._instruments_cache_path = instruments_cache_path or ZERODHA_INSTRUMENTS_CACHE_PATH

        self._kite = None
        self._instrument_tokens = None
        self._last_request_at = 0.0

    # ------------------------------------------------------------------
    # Configuration / auth
    # ------------------------------------------------------------------
    def _read_cached_access_token(self):
        """
        Returns the access token saved by zerodha_login.py, or None.

        Tokens die at 6 AM IST daily, so a cached token from a previous day
        is treated as absent rather than handed out to fail later with a
        confusing 403.
        """
        path = self._token_cache_path
        if not path.exists():
            return None

        try:
            with open(path, "r", encoding="utf-8") as file:
                cached = json.load(file)
        except (OSError, json.JSONDecodeError):
            return None

        # Valid JSON is not necessarily the object we wrote (e.g. "[]").
        if not isinstance(cached, dict):
            return None

        token = cached.get("access_token")
        generated_at = cached.get("generated_at")
        if not token or not generated_at:
            return None

        try:
            generated = datetime.fromisoformat(generated_at)
        except ValueError:
            return None

        # Expiry is "6 AM the morning after the token was issued".
        expiry = (generated + timedelta(days=1)).replace(
            hour=6, minute=0, second=0, microsecond=0
        )
        if datetime.now() >= expiry:
            return None

        return token

    def _resolve_access_token(self):
        return self._explicit_access_token or self._read_cached_access_token()

    def ensure_ready(self):
        """
        Raises ProviderNotConfigured with an actionable message if anything
        needed to talk to Kite is missing. Called before every real request
        and by /api/meta, so problems surface as clear text rather than a
        stack trace deep inside a fetch.
        """
        try:
            import kiteconnect  # noqa: F401
        except ImportError as error:
            raise ProviderNotConfigured(
                "The 'kiteconnect' package is not installed. "
                "Run: pip install kiteconnect"
            ) from error

        if not self._api_key:
            raise ProviderNotConfigured(
                "ZERODHA_API_KEY is not set. Create a Kite Connect app at "
                "https://developers.kite.trade/ and put the API key in your .env file."
            )

        if not self._resolve_access_token():
            raise ProviderNotConfigured(
                "No valid Zerodha access token. Kite tokens expire at 6 AM IST daily - "
                "run `python zerodha_login.py` to generate a fresh one."
            )

        return None

    def _client(self):
        """Returns an authenticated KiteConnect client, building it once."""
        if self._kite is not None:
            return self._kite

        self.ensure_ready()

        from kiteconnect import KiteConnect

        kite = KiteConnect(api_key=self._api_key)
        kite.set_access_token(self._resolve_access_token())
        self._kite = kite
        return kite

    # ------------------------------------------------------------------
    # Symbol -> instrument_token
    # ------------------------------------------------------------------
    def _throttle(self, min_interval=_HISTORICAL_MIN_INTERVAL_SECONDS):
        """Spaces out consecutive API calls to respect Kite's rate limits."""
        elapsed = time.monotonic() - self._last_request_at
        if elapsed < min_interval:
            time.sleep(min_interval - elapsed)
        self._last_request_at = time.monotonic()

    def _load_instruments(self):
        """
        Builds (and caches for a day) a {tradingsymbol: instrument_token} map
        for NSE equities.

        Kite's historical endpoint needs the numeric token, and the only way
        to get it is this full dump - so it's fetched once and reused rather
        than re-downloaded per stock.
        """
        if self._instrument_tokens is not None:
            return self._instrument_tokens

        cache_path = self._instruments_cache_path
        if cache_path.exists():
            age = time.time() - cache_path.stat().st_mtime
            if age < _INSTRUMENTS_CACHE_MAX_AGE_SECONDS:
                try:
                    with open(cache_path, "r", encoding="utf-8") as file:
                        cached = json.load(file)
                    if isinstance(cached, dict) and cached:
                        self._instrument_tokens = cached
                        return cached
                except (OSError, json.JSONDecodeError):
                    pass  # Corrupt cache - fall through and re-fetch.

        kite = self._client()
        self._throttle()
        try:
            instruments = kite.instruments("NSE")
        except Exception as error:
            raise ProviderError(f"Failed to download Zerodha instrument list: {error}") from error

        # Equities only - we don't analyse futures/options, and including
        # them would let a derivative shadow a stock with the same name.
        tokens = {
            row["tradingsymbol"]: row["instrument_token"]
            for row in instruments
            if row.get("segment") == "NSE" and row.get("instrument_type") == "EQ"
        }

        try:
            cache_path.parent.mkdir(parents=True, exist_ok=True)
            with open(cache_path, "w", encoding="utf-8") as file:
                json.dump(tokens, file)
        except OSError:
            pass  # A non-writable cache is not fatal, just slower.

        self._instrument_tokens = tokens
        return tokens

    def _instrument_token(self, symbol):
        symbol = symbol.upper()
        token = self._load_instruments().get(symbol)
        if token is None:
            raise SymbolNotFound(f"'{symbol}' is not a listed NSE equity in Zerodha's instrument list.")
        return token

    # ------------------------------------------------------------------
    # Price history
    # ------------------------------------------------------------------
    def get_price_history(self, symbol, days):
        kite = self._client()
        token = self._instrument_token(symbol)

        to_date = datetime.now()
        from_date = to_date - timedelta(days=days)

        self._throttle()
        try:
            candles = kite.historical_data(
                instrument_token=token,
                from_date=from_date,
                to_date=to_date,
                interval="day",
            )
        except Exception as error:
            raise ProviderError(
                f"Zerodha historical_data failed for '{symbol}': {error}"
            ) from error

        if not candles:
            raise SymbolNotFound(f"Zerodha returned no candles for '{symbol}'.")

        # Kite returns [{date, open, high, low, close, volume}, ...] - rename
        # to the capitalised column names the analysis engine expects, so it
        # never has to know which provider produced the frame.
        df = pd.DataFrame(candles).rename(
            columns={
                "date": "Date",
                "open": "Open",
                "high": "High",
                "low": "Low",
                "close": "Close",
                "volume": "Volume",
            }
        )

        missing = [column for column in PRICE_HISTORY_COLUMNS if column not in df.columns]
        if missing:
            raise ProviderError(
                f"Zerodha response for '{symbol}' is missing columns: {', '.join(missing)}"
            )

        # Kite timestamps are timezone-aware (IST); drop the tz so the saved
        # CSV matches the naive dates the yfinance path produces and the two
        # providers stay interchangeable.
        df["Date"] = pd.to_datetime(df["Date"]).dt.tz_localize(None)

        return df[PRICE_HISTORY_COLUMNS].sort_values("Date").reset_index(drop=True)

    # ------------------------------------------------------------------
    # Live price (not used by the analysis pipeline yet)
    # ------------------------------------------------------------------
    def get_last_price(self, symbol):
        """
        Last traded price via /quote/ltp.

        Not wired into the app yet: the current UI shows the most recent
        DAILY CLOSE from the saved CSV, which is what a longer-term
        analysis tool actually wants. This exists so intraday prices are a
        small step away once Zerodha is live.
        """
        kite = self._client()
        instrument = f"NSE:{symbol.upper()}"

        self._throttle(min_interval=1.0)  # /quote limit is 1 req/sec.
        try:
            response = kite.ltp([instrument])
        except Exception as error:
            raise ProviderError(f"Zerodha ltp failed for '{symbol}': {error}") from error

        # Kite omits the key entirely for unknown/expired instruments rather
        # than returning null, so this must be checked, not assumed.
        if instrument not in response:
            raise SymbolNotFound(f"Zerodha returned no quote for '{symbol}'.")

        return response[instrument]["last_price"]
