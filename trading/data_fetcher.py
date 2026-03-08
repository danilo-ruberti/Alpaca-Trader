"""
trading/data_fetcher.py
-----------------------
Fetches historical OHLCV (Open/High/Low/Close/Volume) bar data from
the Alpaca Markets Data API.

Responsibilities:
  - Accept symbol, timeframe, and date range as parameters
  - Return a clean pandas DataFrame indexed by timestamp
  - Handle API errors gracefully with logging and retries
"""

from __future__ import annotations

import time
from datetime import datetime, timedelta, timezone

import pandas as pd

from trading.alpaca_client import get_client
from config import settings
from utils.logger import get_logger

logger = get_logger(__name__)

# Alpaca free-tier data feed (use "iex" for free, "sip" for paid)
_DATA_FEED = "iex"


def fetch_bars(
    symbol: str,
    timeframe: str = settings.DEFAULT_TIMEFRAME,
    start: str | None = None,
    end: str | None = None,
    lookback_days: int = settings.DEFAULT_LOOKBACK_DAYS,
    max_retries: int = 3,
) -> pd.DataFrame:
    """
    Fetch OHLCV bars for a single symbol.

    Parameters
    ----------
    symbol       : ticker symbol, e.g. "AAPL"
    timeframe    : Alpaca timeframe string, e.g. "1Day", "1Hour"
    start        : ISO-8601 start date string (optional)
    end          : ISO-8601 end date string (optional, defaults to today)
    lookback_days: number of calendar days to look back when start is None
    max_retries  : number of retry attempts on transient API failures

    Returns
    -------
    pd.DataFrame with columns [open, high, low, close, volume, trade_count,
    vwap] indexed by a tz-aware DatetimeIndex named 'timestamp'.
    """
    client = get_client()

    # Build date range
    now_utc = datetime.now(timezone.utc)
    end_dt = end or now_utc.strftime("%Y-%m-%d")
    start_dt = start or (now_utc - timedelta(days=lookback_days)).strftime("%Y-%m-%d")

    logger.info(
        "Fetching %s bars for %s from %s to %s ...",
        timeframe, symbol, start_dt, end_dt,
    )

    for attempt in range(1, max_retries + 1):
        try:
            bars = client.get_bars(
                symbol,
                timeframe,
                start=start_dt,
                end=end_dt,
                feed=_DATA_FEED,
                adjustment="raw",
            ).df

            if bars.empty:
                logger.warning("No data returned for %s.", symbol)
                return pd.DataFrame()

            # Normalise index and column names
            bars.index.name = "timestamp"
            bars.columns = [c.lower() for c in bars.columns]

            logger.info(
                "Fetched %d bars for %s (%.2f years).",
                len(bars), symbol, len(bars) / 252,
            )
            return bars

        except Exception as exc:  # noqa: BLE001
            logger.warning(
                "Attempt %d/%d failed for %s: %s",
                attempt, max_retries, symbol, exc,
            )
            if attempt < max_retries:
                time.sleep(2 ** attempt)   # exponential back-off
            else:
                logger.error("All retries exhausted for %s.", symbol)
                raise


def fetch_multiple(
    symbols: list[str],
    timeframe: str = settings.DEFAULT_TIMEFRAME,
    lookback_days: int = settings.DEFAULT_LOOKBACK_DAYS,
) -> dict[str, pd.DataFrame]:
    """
    Fetch bars for a list of symbols.

    Returns
    -------
    dict mapping symbol -> DataFrame
    """
    results: dict[str, pd.DataFrame] = {}
    for sym in symbols:
        try:
            results[sym] = fetch_bars(sym, timeframe, lookback_days=lookback_days)
        except Exception as exc:  # noqa: BLE001
            logger.error("Skipping %s due to error: %s", sym, exc)
    return results
