"""
analysis/exploratory_analysis.py
---------------------------------
Exploratory Data Analysis (EDA) utilities for market data.

Responsibilities:
  - Print descriptive statistics
  - Compute and overlay moving averages
  - Generate and save matplotlib charts
  - Provide a quick one-call summary for any symbol's DataFrame
"""

from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import matplotlib.dates as mdates
import pandas as pd

from trading import indicators
from utils.logger import get_logger

logger = get_logger(__name__)

# Where to save generated plots
_PLOT_DIR = Path(__file__).resolve().parent.parent / "data" / "plots"
_PLOT_DIR.mkdir(parents=True, exist_ok=True)


# ---------------------------------------------------------------------------
# Descriptive statistics
# ---------------------------------------------------------------------------

def print_summary(df: pd.DataFrame, symbol: str) -> None:
    """Print basic statistics for a OHLCV DataFrame."""
    print(f"\n{'=' * 60}")
    print(f"  EDA Summary — {symbol}")
    print(f"{'=' * 60}")
    print(f"  Rows      : {len(df)}")
    print(f"  Date range: {df.index[0].date()} → {df.index[-1].date()}")
    print(f"  Columns   : {list(df.columns)}")
    print()
    print(df[["open", "high", "low", "close", "volume"]].describe().round(2))
    print()


# ---------------------------------------------------------------------------
# Moving average chart
# ---------------------------------------------------------------------------

def plot_moving_averages(
    df: pd.DataFrame,
    symbol: str,
    windows: list[int] | None = None,
    save: bool = True,
) -> Path | None:
    """
    Plot close price with Simple Moving Averages overlaid.

    Parameters
    ----------
    df      : OHLCV DataFrame with a DatetimeIndex
    symbol  : ticker symbol (used for title and filename)
    windows : list of SMA window sizes (default [5, 20])
    save    : if True, save the figure to data/plots/

    Returns
    -------
    Path to the saved figure, or None if save=False.
    """
    if windows is None:
        windows = [5, 20]

    close = df["close"]

    fig, axes = plt.subplots(2, 1, figsize=(14, 8), sharex=True,
                             gridspec_kw={"height_ratios": [3, 1]})
    fig.suptitle(f"{symbol} — Price & Moving Averages", fontsize=14, fontweight="bold")

    # --- Top panel: price + MAs ---
    ax1 = axes[0]
    ax1.plot(close.index, close, label="Close", color="steelblue", linewidth=1.2)

    colors = ["darkorange", "crimson", "green", "purple"]
    for i, w in enumerate(windows):
        ma = indicators.sma(close, w)
        ax1.plot(ma.index, ma, label=f"SMA {w}", color=colors[i % len(colors)],
                 linewidth=1.0, linestyle="--")

    ax1.set_ylabel("Price (USD)")
    ax1.legend(loc="upper left")
    ax1.grid(True, alpha=0.3)

    # --- Bottom panel: volume bar chart ---
    ax2 = axes[1]
    ax2.bar(df.index, df["volume"] / 1e6, color="steelblue", alpha=0.5, width=1)
    ax2.set_ylabel("Volume (M)")
    ax2.set_xlabel("Date")
    ax2.xaxis.set_major_formatter(mdates.DateFormatter("%Y-%m"))
    ax2.xaxis.set_major_locator(mdates.MonthLocator(interval=2))
    ax2.grid(True, alpha=0.3)

    plt.xticks(rotation=30)
    plt.tight_layout()

    if save:
        path = _PLOT_DIR / f"{symbol}_ma_plot.png"
        fig.savefig(path, dpi=150, bbox_inches="tight")
        logger.info("Plot saved to %s", path)
        plt.close(fig)
        return path

    plt.show()
    return None


# ---------------------------------------------------------------------------
# Returns distribution
# ---------------------------------------------------------------------------

def plot_returns_distribution(
    df: pd.DataFrame,
    symbol: str,
    save: bool = True,
) -> Path | None:
    """
    Plot histogram of daily log returns.

    Returns
    -------
    Path to the saved figure, or None if save=False.
    """
    import numpy as np

    log_returns = np.log(df["close"] / df["close"].shift(1)).dropna()

    fig, ax = plt.subplots(figsize=(10, 5))
    ax.hist(log_returns, bins=60, color="steelblue", edgecolor="white", alpha=0.8)
    ax.axvline(log_returns.mean(), color="crimson", linestyle="--",
               label=f"Mean: {log_returns.mean():.4f}")
    ax.set_title(f"{symbol} — Daily Log-Return Distribution")
    ax.set_xlabel("Log Return")
    ax.set_ylabel("Frequency")
    ax.legend()
    ax.grid(True, alpha=0.3)
    plt.tight_layout()

    if save:
        path = _PLOT_DIR / f"{symbol}_returns_dist.png"
        fig.savefig(path, dpi=150, bbox_inches="tight")
        logger.info("Returns distribution plot saved to %s", path)
        plt.close(fig)
        return path

    plt.show()
    return None


# ---------------------------------------------------------------------------
# One-stop EDA entry point
# ---------------------------------------------------------------------------

def run_eda(df: pd.DataFrame, symbol: str) -> None:
    """
    Run the full exploratory analysis pipeline for a single symbol.

    Steps:
      1. Print descriptive statistics
      2. Plot price + SMA5 + SMA20
      3. Plot daily log-return distribution
    """
    if df.empty:
        logger.warning("Cannot run EDA — DataFrame for %s is empty.", symbol)
        return

    print_summary(df, symbol)
    plot_moving_averages(df, symbol, windows=[5, 20])
    plot_returns_distribution(df, symbol)
    logger.info("EDA complete for %s. Charts saved to data/plots/", symbol)
