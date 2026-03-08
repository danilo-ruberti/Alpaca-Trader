"""
trading/live_loop.py
--------------------
Minute-by-minute orchestration engine for live / paper trading.

Runtime flow (called once per completed minute bar)
---------------------------------------------------
1. Fetch the last WARMUP_BARS of 1-minute bars.
2. Evaluate the strategy on the full bar history.
3. Read current position and open orders.
4. If the signal calls for a trade AND no open order exists:
      - BUY  signal + flat position → submit buy
      - SELL signal + long position → submit sell
5. Log the bar, decision, and any trade to the session CSV files.
6. Sleep until the next completed minute bar.

Stop behaviour (Ctrl-C or market close)
----------------------------------------
- Cancel stale open orders.
- Optionally flatten the position (controlled by FLATTEN_ON_STOP).
- Write the session summary.
"""

from __future__ import annotations

import signal
import sys
import pandas as pd

from config import settings
from trading.alpaca_client import get_account_info
from trading.data_fetcher import fetch_bars
from trading.indicators import sma
from trading.market_clock import (
    get_clock_info,
    is_market_open,
    sleep_until_next_bar,
    wait_for_market_open,
)
from trading.order_manager import cancel_open_orders, has_open_order, submit_market_order
from trading.portfolio import flatten_position, get_account_snapshot, get_position, is_flat, is_long
from trading.session_recorder import SessionRecorder
from trading.strategy_base import Signal
from trading.strategies.moving_average_cross import MovingAverageCrossStrategy
from utils.logger import get_logger

logger = get_logger(__name__)


# ---------------------------------------------------------------------------
# Graceful shutdown
# ---------------------------------------------------------------------------

_STOP_REQUESTED = False


def _handle_sigint(signum, frame):  # noqa: ANN001
    global _STOP_REQUESTED
    logger.info("Shutdown signal received — finishing current bar then stopping.")
    _STOP_REQUESTED = True


signal.signal(signal.SIGINT, _handle_sigint)
signal.signal(signal.SIGTERM, _handle_sigint)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _fetch_recent_bars(symbol: str, warmup_bars: int) -> pd.DataFrame:
    """
    Fetch the most recent ``warmup_bars`` 1-minute bars.

    We ask for 3 calendar days to guarantee we get enough bars even on
    short trading days.  The result is trimmed to the last ``warmup_bars``
    rows so the rolling windows are always exactly the right size.
    """
    df = fetch_bars(
        symbol=symbol,
        timeframe=settings.LIVE_TIMEFRAME,
        lookback_days=3,
    )
    if df.empty:
        return df
    return df.tail(warmup_bars)


def _merge_bars(existing: pd.DataFrame, fresh: pd.DataFrame) -> pd.DataFrame:
    """Concatenate and deduplicate on the timestamp index, keep the last."""
    if existing.empty:
        return fresh
    combined = pd.concat([existing, fresh])
    combined = combined[~combined.index.duplicated(keep="last")]
    return combined.sort_index()


# ---------------------------------------------------------------------------
# Decision logic (pure function — easy to unit-test)
# ---------------------------------------------------------------------------

def should_buy(signal: Signal, symbol: str) -> bool:
    return (
        signal == Signal.BUY
        and is_flat(symbol)
        and not has_open_order(symbol)
    )


def should_sell(signal: Signal, symbol: str) -> bool:
    return (
        signal == Signal.SELL
        and is_long(symbol)
        and not has_open_order(symbol)
    )


# ---------------------------------------------------------------------------
# Main loop
# ---------------------------------------------------------------------------

def run_live_loop() -> None:
    """
    Entry point for live / paper trading.

    Blocks until market close or Ctrl-C.
    """
    global _STOP_REQUESTED

    symbol = settings.LIVE_SYMBOL
    qty = settings.ORDER_QTY

    logger.info("=" * 60)
    logger.info("  Live Loop  |  Symbol: %s  |  Mode: %s", symbol, settings.TRADING_MODE)
    logger.info("  Strategy  : MovingAverageCross  fast=%d  slow=%d",
                settings.FAST_MA_WINDOW, settings.SLOW_MA_WINDOW)
    logger.info("=" * 60)

    # --- Verify account --------------------------------------------------
    account = get_account_info()
    logger.info(
        "Account OK | equity=$%.2f | buying_power=$%.2f",
        account["portfolio_value"], account["buying_power"],
    )

    # --- Wait for market open (non-blocking during market hours) ---------
    if not wait_for_market_open(should_stop=lambda: _STOP_REQUESTED):
        logger.info("Live loop stopped before market open.")
        return

    # --- Initialise objects ----------------------------------------------
    strategy = MovingAverageCrossStrategy()
    recorder = SessionRecorder(symbol)
    strategy.on_start()

    # --- Warm-up: pull recent history ------------------------------------
    logger.info("Fetching %d warm-up bars for %s ...", settings.WARMUP_BARS, symbol)
    bars = _fetch_recent_bars(symbol, settings.WARMUP_BARS)
    if bars.empty:
        logger.error("No warm-up data available — aborting.")
        sys.exit(1)
    logger.info("Warm-up complete: %d bars loaded.", len(bars))

    n_bars_processed = 0
    n_trades = 0

    # --- Minute loop -----------------------------------------------------
    try:
        while not _STOP_REQUESTED:
            # Check market is still open
            if not is_market_open():
                clock_info = get_clock_info()
                logger.info(
                    "Market closed. Next open: %s. Stopping loop.",
                    clock_info["next_open"],
                )
                break

            # Sleep until the next completed bar is available
            if not sleep_until_next_bar(
                buffer_seconds=5,
                should_stop=lambda: _STOP_REQUESTED,
            ):
                break

            # Refresh bar data
            fresh = _fetch_recent_bars(symbol, settings.WARMUP_BARS)
            if fresh.empty:
                logger.warning("Empty bar fetch — skipping this minute.")
                continue

            prev_latest_ts = bars.index.max()
            bars = _merge_bars(bars, fresh)
            if bars.index.max() == prev_latest_ts:
                logger.info("No new completed bar yet — skipping this cycle.")
                continue

            latest_bar = bars.iloc[-1]
            n_bars_processed += 1

            # Compute indicators for logging
            close = bars["close"]
            fast_ma_val = sma(close, settings.FAST_MA_WINDOW).iloc[-1]
            slow_ma_val = sma(close, settings.SLOW_MA_WINDOW).iloc[-1]

            # Generate signal
            sig = strategy.on_bar(latest_bar, bars)

            # Read position
            pos = get_position(symbol)
            pos_str = f"LONG {pos['qty']}" if pos else "FLAT"

            # Record bar and decision
            recorder.log_bar(latest_bar)
            recorder.log_decision(latest_bar, fast_ma_val, slow_ma_val, int(sig), pos_str)

            # Execute trade if warranted
            if should_buy(sig, symbol):
                logger.info(">>> BUY signal | %s | %d shares", symbol, qty)
                order = submit_market_order(symbol, qty, "buy")
                recorder.log_trade(int(sig), "buy", qty, order)
                if order:
                    n_trades += 1

            elif should_sell(sig, symbol):
                logger.info(">>> SELL signal | %s | %d shares", symbol, qty)
                order = submit_market_order(symbol, qty, "sell")
                recorder.log_trade(int(sig), "sell", qty, order)
                if order:
                    n_trades += 1

            else:
                logger.info(
                    "HOLD | close=%.4f | SMA%d=%.4f | SMA%d=%.4f | pos=%s",
                    latest_bar["close"],
                    settings.FAST_MA_WINDOW, fast_ma_val,
                    settings.SLOW_MA_WINDOW, slow_ma_val,
                    pos_str,
                )

    except Exception as exc:
        logger.exception("Unexpected error in live loop: %s", exc)

    finally:
        _shutdown(symbol, recorder, n_bars_processed, n_trades)
        strategy.on_stop()


def _shutdown(
    symbol: str,
    recorder: SessionRecorder,
    n_bars: int,
    n_trades: int,
) -> None:
    """Graceful teardown: cancel orders, optionally flatten, write summary."""
    logger.info("--- Shutdown sequence ---")

    cancelled = cancel_open_orders(symbol)
    logger.info("Cancelled %d stale open orders.", cancelled)

    if settings.FLATTEN_ON_STOP:
        flatten_position(symbol)
    else:
        pos = get_position(symbol)
        if pos:
            logger.info(
                "Position left open: %s %d shares (FLATTEN_ON_STOP=false).",
                pos["side"].upper(), pos["qty"],
            )

    account = get_account_snapshot()
    recorder.write_summary(account, n_bars, n_trades)

    logger.info(
        "Session complete | bars=%d | trades=%d | equity=$%.2f",
        n_bars, n_trades, account["equity"],
    )
