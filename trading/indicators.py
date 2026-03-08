"""
trading/indicators.py
---------------------
Technical indicator library.

All functions accept a pd.Series (typically the 'close' price column)
and return a pd.Series of the same length, enabling easy chaining.

Current indicators:
  - Simple Moving Average (SMA)
  - Exponential Moving Average (EMA)
  - Relative Strength Index (RSI)    — placeholder skeleton
  - MACD                             — placeholder skeleton

New indicators can be added here and will be automatically available
to all strategy classes that import this module.
"""

from __future__ import annotations

import pandas as pd
import numpy as np


# ---------------------------------------------------------------------------
# Moving averages
# ---------------------------------------------------------------------------

def sma(series: pd.Series, window: int) -> pd.Series:
    """
    Simple Moving Average.

    Parameters
    ----------
    series : price series (e.g. df['close'])
    window : look-back period in bars

    Returns
    -------
    pd.Series named 'SMA_{window}'
    """
    return series.rolling(window=window, min_periods=window).mean().rename(f"SMA_{window}")


def ema(series: pd.Series, span: int) -> pd.Series:
    """
    Exponential Moving Average.

    Parameters
    ----------
    series : price series
    span   : EMA span (roughly equivalent to period)

    Returns
    -------
    pd.Series named 'EMA_{span}'
    """
    return series.ewm(span=span, adjust=False).mean().rename(f"EMA_{span}")


# ---------------------------------------------------------------------------
# Momentum
# ---------------------------------------------------------------------------

def rsi(series: pd.Series, period: int = 14) -> pd.Series:
    """
    Relative Strength Index (Wilder's smoothing).

    Parameters
    ----------
    series : close price series
    period : RSI look-back period (default 14)

    Returns
    -------
    pd.Series named 'RSI_{period}' with values in [0, 100]
    """
    delta = series.diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)

    avg_gain = gain.ewm(alpha=1 / period, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1 / period, adjust=False).mean()

    rs = avg_gain / avg_loss.replace(0, np.nan)
    return (100 - 100 / (1 + rs)).rename(f"RSI_{period}")


# ---------------------------------------------------------------------------
# Trend
# ---------------------------------------------------------------------------

def macd(
    series: pd.Series,
    fast: int = 12,
    slow: int = 26,
    signal: int = 9,
) -> pd.DataFrame:
    """
    MACD — Moving Average Convergence/Divergence.

    Parameters
    ----------
    series : close price series
    fast   : fast EMA span (default 12)
    slow   : slow EMA span (default 26)
    signal : signal line EMA span (default 9)

    Returns
    -------
    pd.DataFrame with columns ['MACD', 'signal', 'histogram']
    """
    fast_ema = ema(series, fast)
    slow_ema = ema(series, slow)
    macd_line = (fast_ema - slow_ema).rename("MACD")
    signal_line = macd_line.ewm(span=signal, adjust=False).mean().rename("signal")
    histogram = (macd_line - signal_line).rename("histogram")
    return pd.concat([macd_line, signal_line, histogram], axis=1)


# ---------------------------------------------------------------------------
# Volatility
# ---------------------------------------------------------------------------

def bollinger_bands(
    series: pd.Series,
    window: int = 20,
    num_std: float = 2.0,
) -> pd.DataFrame:
    """
    Bollinger Bands.

    Returns
    -------
    pd.DataFrame with columns ['BB_middle', 'BB_upper', 'BB_lower']
    """
    middle = sma(series, window).rename("BB_middle")
    std = series.rolling(window=window).std()
    upper = (middle + num_std * std).rename("BB_upper")
    lower = (middle - num_std * std).rename("BB_lower")
    return pd.concat([middle, upper, lower], axis=1)
