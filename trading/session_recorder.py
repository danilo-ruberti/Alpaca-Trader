"""
trading/session_recorder.py
---------------------------
Persists every bar and every decision made during a live session to CSV.

Creates three files per session under data/sessions/<date>/:
  - bars.csv         — every 1-minute bar appended in real time
  - decisions.csv    — signal + indicator values every bar
  - trades.csv       — order submissions with id, side, qty, status

These files are the primary evidence for the course write-up.
"""

from __future__ import annotations

import csv
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from config import settings
from utils.logger import get_logger

logger = get_logger(__name__)


class SessionRecorder:
    """
    Manages three append-only CSV log files for one trading session.

    Usage
    -----
        recorder = SessionRecorder(symbol="AAPL")
        recorder.log_bar(bar)
        recorder.log_decision(bar, fast_ma, slow_ma, signal)
        recorder.log_trade(order, signal)
        recorder.write_summary(account)
    """

    def __init__(self, symbol: str) -> None:
        self.symbol = symbol
        date_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        self._dir: Path = settings.SESSION_DIR / date_str
        self._dir.mkdir(parents=True, exist_ok=True)

        self._bars_path = self._dir / f"{symbol}_bars.csv"
        self._decisions_path = self._dir / f"{symbol}_decisions.csv"
        self._trades_path = self._dir / f"{symbol}_trades.csv"

        self._init_csv(
            self._bars_path,
            ["timestamp", "open", "high", "low", "close", "volume"],
        )
        self._init_csv(
            self._decisions_path,
            ["timestamp", "close", "fast_ma", "slow_ma", "signal", "position"],
        )
        self._init_csv(
            self._trades_path,
            ["timestamp", "symbol", "signal", "side", "qty", "order_id", "status"],
        )

        logger.info("Session recorder initialised. Logs → %s", self._dir)

    # ------------------------------------------------------------------
    # Internal
    # ------------------------------------------------------------------

    @staticmethod
    def _init_csv(path: Path, headers: list[str]) -> None:
        """Write headers only if the file does not already exist."""
        if not path.exists():
            with open(path, "w", newline="") as f:
                csv.writer(f).writerow(headers)

    @staticmethod
    def _append_row(path: Path, row: list) -> None:
        with open(path, "a", newline="") as f:
            csv.writer(f).writerow(row)

    # ------------------------------------------------------------------
    # Public logging methods
    # ------------------------------------------------------------------

    def log_bar(self, bar: pd.Series) -> None:
        """Append one OHLCV bar to bars.csv."""
        self._append_row(self._bars_path, [
            bar.name,
            round(bar.get("open", float("nan")), 4),
            round(bar.get("high", float("nan")), 4),
            round(bar.get("low", float("nan")), 4),
            round(bar["close"], 4),
            int(bar.get("volume", 0)),
        ])

    def log_decision(
        self,
        bar: pd.Series,
        fast_ma: float,
        slow_ma: float,
        signal: int,
        position: str,
    ) -> None:
        """Append one decision row to decisions.csv."""
        self._append_row(self._decisions_path, [
            bar.name,
            round(bar["close"], 4),
            round(fast_ma, 4) if fast_ma == fast_ma else "NaN",  # NaN check
            round(slow_ma, 4) if slow_ma == slow_ma else "NaN",
            signal,
            position,
        ])

    def log_trade(
        self,
        signal: int,
        side: str,
        qty: int,
        order,                   # Alpaca order object (may be None)
    ) -> None:
        """Append one trade row to trades.csv."""
        ts = datetime.now(timezone.utc).isoformat()
        order_id = getattr(order, "id", "N/A") if order else "N/A"
        status = getattr(order, "status", "failed") if order else "failed"
        self._append_row(self._trades_path, [
            ts, self.symbol, signal, side, qty, order_id, status,
        ])

    def write_summary(self, account: dict, n_bars: int, n_trades: int) -> None:
        """Write a plain-text session summary file."""
        path = self._dir / f"{self.symbol}_summary.txt"
        ts = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
        lines = [
            f"Session Summary — {self.symbol}",
            f"Generated : {ts}",
            f"Bars processed : {n_bars}",
            f"Trades placed  : {n_trades}",
            f"Equity         : ${account.get('equity', 0):.2f}",
            f"Buying power   : ${account.get('buying_power', 0):.2f}",
            f"Portfolio value: ${account.get('portfolio_value', 0):.2f}",
        ]
        path.write_text("\n".join(lines) + "\n")
        logger.info("Session summary written to %s", path)
