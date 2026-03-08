"""
trading/strategies/moving_average_cross.py
------------------------------------------
Concrete strategy: Simple Moving-Average Crossover.

Logic
-----
- Compute a fast SMA and a slow SMA on the close price series.
- BUY  when the fast MA crosses ABOVE the slow MA (bullish crossover).
- SELL when the fast MA crosses BELOW the slow MA (bearish crossover).
- HOLD otherwise.

The strategy is stateless — it operates on the full bar history passed
to it each call, so it can be used identically in backtests and in the
live minute loop.

Parameters (via ``params`` dict or settings defaults)
------------------------------------------------------
fast  : int  — fast MA window  (default FAST_MA_WINDOW from settings)
slow  : int  — slow MA window  (default SLOW_MA_WINDOW from settings)
"""

from __future__ import annotations

import pandas as pd

from config import settings
from trading.strategy_base import Signal, StrategyBase
from trading import indicators
from utils.logger import get_logger

logger = get_logger(__name__)


class MovingAverageCrossStrategy(StrategyBase):
    """SMA crossover strategy for 1-minute (or any timeframe) bar data."""

    name = "MovingAverageCross"

    def __init__(self, params: dict | None = None) -> None:
        super().__init__(params)
        self.fast: int = self.params.get("fast", settings.FAST_MA_WINDOW)
        self.slow: int = self.params.get("slow", settings.SLOW_MA_WINDOW)

        if self.fast >= self.slow:
            raise ValueError(
                f"fast window ({self.fast}) must be < slow window ({self.slow})."
            )

    # ------------------------------------------------------------------
    # Batch interface — used by backtesting / EDA
    # ------------------------------------------------------------------

    def generate_signals(self, df: pd.DataFrame) -> pd.Series:
        """
        Vectorised signal generation over the entire history.

        Returns
        -------
        pd.Series[Signal] aligned to df.index.
        NaN rows (insufficient warm-up) are filled with HOLD.
        """
        close = df["close"]
        fast_ma = indicators.sma(close, self.fast)
        slow_ma = indicators.sma(close, self.slow)

        # Crossover: fast crosses above slow
        prev_fast = fast_ma.shift(1)
        prev_slow = slow_ma.shift(1)

        signals = pd.Series(Signal.HOLD, index=df.index, dtype=int)
        signals[(fast_ma > slow_ma) & (prev_fast <= prev_slow)] = Signal.BUY
        signals[(fast_ma < slow_ma) & (prev_fast >= prev_slow)] = Signal.SELL

        # Rows where either MA is NaN have no valid signal
        no_data = fast_ma.isna() | slow_ma.isna()
        signals[no_data] = Signal.HOLD

        return signals

    # ------------------------------------------------------------------
    # Single-bar interface — used by the live loop
    # ------------------------------------------------------------------

    def on_bar(self, bar: pd.Series, history: pd.DataFrame) -> Signal:  # type: ignore[override]
        """
        Evaluate the strategy on the latest completed bar.

        Parameters
        ----------
        bar     : the most recent completed bar (row from history)
        history : full rolling window of bars including ``bar``

        Returns
        -------
        Signal enum value for this bar only.
        """
        if len(history) < self.slow + 1:
            logger.debug(
                "Not enough bars (%d) for slow MA (%d) — holding.",
                len(history), self.slow,
            )
            return Signal.HOLD

        signals = self.generate_signals(history)
        latest_signal = Signal(signals.iloc[-1])

        logger.info(
            "Bar %s | close=%.4f | SMA%d=%.4f | SMA%d=%.4f | signal=%s",
            bar.name,
            bar["close"],
            self.fast,
            indicators.sma(history["close"], self.fast).iloc[-1],
            self.slow,
            indicators.sma(history["close"], self.slow).iloc[-1],
            latest_signal.name,
        )

        return latest_signal
