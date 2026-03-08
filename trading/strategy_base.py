"""
trading/strategy_base.py
------------------------
Abstract base class for all trading strategies.

"""

from __future__ import annotations

from abc import ABC, abstractmethod
from enum import IntEnum

import pandas as pd

from utils.logger import get_logger

logger = get_logger(__name__)


class Signal(IntEnum):
    """Canonical trading signal values."""
    SELL = -1
    HOLD = 0
    BUY = 1


class StrategyBase(ABC):
    """
    Abstract base class every concrete strategy must implement.

    Attributes
    ----------
    name    : human-readable strategy name (set in subclass)
    params  : dict of strategy-specific hyperparameters
    """

    name: str = "BaseStrategy"

    def __init__(self, params: dict | None = None) -> None:
        self.params: dict = params or {}
        logger.info("Strategy '%s' initialised with params: %s", self.name, self.params)

    # ------------------------------------------------------------------
    # Core interface — subclasses MUST implement this
    # ------------------------------------------------------------------

    @abstractmethod
    def generate_signals(self, df: pd.DataFrame) -> pd.Series:
        """
        Given a DataFrame of OHLCV data (+ any pre-computed indicators),
        return a Series of Signal values aligned to df's index.

        Parameters
        ----------
        df : DataFrame with at least a 'close' column

        Returns
        -------
        pd.Series[Signal] indexed like df
        """
        ...

    # ------------------------------------------------------------------
    # Optional hooks — subclasses may override
    # ------------------------------------------------------------------

    def on_bar(self, bar: pd.Series) -> Signal:
        """
        Called for each new bar during live / paper execution.
        Default implementation raises NotImplementedError — override
        in live strategies.

        Parameters
        ----------
        bar : a single row of the OHLCV DataFrame

        Returns
        -------
        Signal enum value
        """
        raise NotImplementedError(
            f"Strategy '{self.name}' does not implement on_bar()."
        )

    def on_start(self) -> None:
        """Called once before the strategy begins receiving bars."""
        logger.info("Strategy '%s' started.", self.name)

    def on_stop(self) -> None:
        """Called once when the strategy is stopped."""
        logger.info("Strategy '%s' stopped.", self.name)

    # ------------------------------------------------------------------
    # Convenience helpers available to all subclasses
    # ------------------------------------------------------------------

    def __repr__(self) -> str:
        return f"{self.__class__.__name__}(params={self.params})"
