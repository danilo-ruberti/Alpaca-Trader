"""
trading/market_clock.py
-----------------------
Market-hours helpers and minute-boundary alignment.

Responsibilities:
  - Ask Alpaca whether the market is currently open
  - Sleep until the next completed minute bar is ready
  - Provide the current market session's open/close times
"""

from __future__ import annotations

import time
from collections.abc import Callable
from datetime import datetime, timezone

from trading.alpaca_client import get_client
from utils.logger import get_logger

logger = get_logger(__name__)


# ---------------------------------------------------------------------------
# Market status
# ---------------------------------------------------------------------------

def is_market_open() -> bool:
    """
    Return True if the US equity market is currently open.

    Uses the Alpaca clock endpoint — no local timezone guessing.
    """
    clock = get_client().get_clock()
    return bool(clock.is_open)


def get_clock_info() -> dict:
    """
    Return a dict with market clock details.

    Keys: is_open, next_open (datetime), next_close (datetime)
    """
    clock = get_client().get_clock()
    return {
        "is_open": bool(clock.is_open),
        "next_open": clock.next_open,
        "next_close": clock.next_close,
    }


def _interruptible_sleep(
    total_seconds: float,
    should_stop: Callable[[], bool] | None = None,
    chunk_seconds: float = 1.0,
) -> bool:
    """
    Sleep in small chunks so callers can stop cleanly during long waits.

    Returns True if a stop was requested before the full duration elapsed.
    """
    deadline = time.monotonic() + max(0.0, total_seconds)
    while True:
        if should_stop and should_stop():
            return True

        remaining = deadline - time.monotonic()
        if remaining <= 0:
            return False

        time.sleep(min(chunk_seconds, remaining))


def wait_for_market_open(
    poll_seconds: int = 60,
    should_stop: Callable[[], bool] | None = None,
) -> bool:
    """
    Block until the market opens, logging a status line every minute.

    Returns True when the market opens, or False if a stop was requested.
    """
    while True:
        if should_stop and should_stop():
            logger.info("Stop requested while waiting for market open.")
            return False

        info = get_clock_info()
        if info["is_open"]:
            logger.info("Market is open — starting live loop.")
            return True

        next_open = info["next_open"]
        now_utc = datetime.now(timezone.utc)

        # next_open may be a string or a datetime depending on SDK version
        if isinstance(next_open, str):
            from datetime import datetime as _dt
            next_open = _dt.fromisoformat(next_open.replace("Z", "+00:00"))

        wait_sec = max(0, (next_open - now_utc).total_seconds())
        logger.info(
            "Market closed. Opens at %s (in %.0f min). Checking again in %ds.",
            next_open.strftime("%H:%M %Z"),
            wait_sec / 60,
            poll_seconds,
        )
        if _interruptible_sleep(poll_seconds, should_stop=should_stop):
            logger.info("Stop requested while waiting for market open.")
            return False


# ---------------------------------------------------------------------------
# Minute-bar alignment
# ---------------------------------------------------------------------------

def seconds_until_next_minute(buffer_seconds: int = 5) -> float:
    """
    Return how many seconds to sleep so we wake up at the start of the
    next minute (plus a small buffer for the bar to be published by Alpaca).

    Parameters
    ----------
    buffer_seconds : extra seconds to wait after the minute boundary
                     so the bar is definitely finalised on Alpaca's side
    """
    now = datetime.now(timezone.utc)
    elapsed_in_minute = now.second + now.microsecond / 1_000_000
    remaining = 60.0 - elapsed_in_minute + buffer_seconds
    return remaining


def sleep_until_next_bar(
    buffer_seconds: int = 5,
    should_stop: Callable[[], bool] | None = None,
) -> bool:
    """
    Sleep until the next completed 1-minute bar is expected to be available.

    Example: if called at 09:31:22, sleeps ~43 s so we wake at 09:32:05.

    Returns True if the full wait completed, or False if a stop was requested.
    """
    wait = seconds_until_next_minute(buffer_seconds)
    now_str = datetime.now(timezone.utc).strftime("%H:%M:%S UTC")
    logger.debug("Sleeping %.1f s until next bar (now=%s).", wait, now_str)
    return not _interruptible_sleep(wait, should_stop=should_stop)
