"""
trading/data_storage.py
-----------------------
Persists and loads market data to/from disk.

Responsibilities:
  - Save DataFrames as CSV (human-readable) or Parquet (efficient)
  - Organise files by symbol under data/market_data/
  - Provide a loader so other modules can read cached data without
    hitting the API again
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from config import settings
from utils.logger import get_logger

logger = get_logger(__name__)

# Supported serialisation formats
_FORMATS = {"csv", "parquet"}


def _path_for(symbol: str, fmt: str) -> Path:
    """Return the file path for a given symbol and format."""
    return settings.DATA_DIR / f"{symbol.upper()}.{fmt}"


def save(
    df: pd.DataFrame,
    symbol: str,
    fmt: str = "csv",
) -> Path:
    """
    Save a DataFrame to disk.

    Parameters
    ----------
    df     : DataFrame to save (must have a DatetimeIndex)
    symbol : ticker symbol used as the filename stem
    fmt    : 'csv' or 'parquet'

    Returns
    -------
    Path to the saved file.
    """
    if fmt not in _FORMATS:
        raise ValueError(f"Unsupported format '{fmt}'. Choose from {_FORMATS}.")

    if df.empty:
        logger.warning("DataFrame for %s is empty — nothing saved.", symbol)
        return Path()

    path = _path_for(symbol, fmt)

    if fmt == "csv":
        df.to_csv(path)
    else:
        df.to_parquet(path)

    logger.info("Saved %d rows for %s to %s", len(df), symbol, path)
    return path


def load(symbol: str, fmt: str = "csv") -> pd.DataFrame:
    """
    Load a previously saved DataFrame from disk.

    Parameters
    ----------
    symbol : ticker symbol
    fmt    : 'csv' or 'parquet'

    Returns
    -------
    pd.DataFrame, or empty DataFrame if the file does not exist.
    """
    path = _path_for(symbol, fmt)

    if not path.exists():
        logger.warning("No cached data found for %s at %s", symbol, path)
        return pd.DataFrame()

    if fmt == "csv":
        df = pd.read_csv(path, index_col="timestamp", parse_dates=True)
    else:
        df = pd.read_parquet(path)

    logger.info("Loaded %d rows for %s from %s", len(df), symbol, path)
    return df


def list_saved_symbols(fmt: str = "csv") -> list[str]:
    """Return the list of symbols for which local data files exist."""
    return [p.stem for p in settings.DATA_DIR.glob(f"*.{fmt}")]
