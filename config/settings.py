"""
config/settings.py
------------------
Loads environment variables from a .env file and exposes them as
typed constants consumed by the rest of the project.

Security note:
    API credentials are never hard-coded here.  They must be present
    in a .env file (see .env.example) that is excluded from version
    control via .gitignore.
"""

import os
from pathlib import Path
from dotenv import load_dotenv

# Resolve the project root (two levels up from this file) and load .env
_PROJECT_ROOT = Path(__file__).resolve().parent.parent
_ENV_PATH = _PROJECT_ROOT / ".env"

if not _ENV_PATH.exists():
    raise FileNotFoundError(
        f".env file not found at {_ENV_PATH}. "
        "Copy .env.example to .env and fill in your Alpaca credentials."
    )

load_dotenv(_ENV_PATH)


def _require(key: str) -> str:
    """Read a required environment variable or raise a clear error."""
    value = os.getenv(key)
    if not value:
        raise EnvironmentError(
            f"Required environment variable '{key}' is missing. "
            "Check your .env file."
        )
    return value


# ---------------------------------------------------------------------------
# Alpaca API credentials
# ---------------------------------------------------------------------------
APCA_API_KEY_ID: str = _require("APCA_API_KEY_ID")
APCA_API_SECRET_KEY: str = _require("APCA_API_SECRET_KEY")
APCA_API_BASE_URL: str = _require("APCA_API_BASE_URL")

# ---------------------------------------------------------------------------
# Data storage
# ---------------------------------------------------------------------------
DATA_DIR: Path = _PROJECT_ROOT / "data" / "market_data"
DATA_DIR.mkdir(parents=True, exist_ok=True)

# ---------------------------------------------------------------------------
# Default fetch parameters  (can be overridden per-call)
# ---------------------------------------------------------------------------
DEFAULT_SYMBOLS: list[str] = ["VOO"]
DEFAULT_TIMEFRAME: str = "1Day"      # Alpaca TimeFrame string
DEFAULT_LOOKBACK_DAYS: int = 365     # 1 year of history

# ---------------------------------------------------------------------------
# Live / paper trading runtime parameters
# All values can be overridden in .env
# ---------------------------------------------------------------------------

def _optional(key: str, default: str) -> str:
    """Read an optional environment variable, falling back to a default."""
    return os.getenv(key, default)


TRADING_MODE: str = _optional("TRADING_MODE", "paper")       # "paper" | "live"
LIVE_SYMBOL: str = _optional("LIVE_SYMBOL", "VOO")
LIVE_TIMEFRAME: str = _optional("LIVE_TIMEFRAME", "1Min")    # Alpaca TimeFrame string

FAST_MA_WINDOW: int = int(_optional("FAST_MA_WINDOW", "5"))
SLOW_MA_WINDOW: int = int(_optional("SLOW_MA_WINDOW", "20"))

ORDER_QTY: int = int(_optional("ORDER_QTY", "1"))            # shares per order
WARMUP_BARS: int = int(_optional("WARMUP_BARS", "50"))       # bars fetched on startup
FLATTEN_ON_STOP: bool = _optional("FLATTEN_ON_STOP", "true").lower() == "true"

# Safety guard: warn loudly if pointed at the live endpoint
_PAPER_URL = "paper-api.alpaca.markets"
if TRADING_MODE == "live" and _PAPER_URL not in APCA_API_BASE_URL:
    import warnings
    warnings.warn(
        "TRADING_MODE=live with a non-paper endpoint detected. "
        "Real money is at risk.",
        stacklevel=2,
    )

# Directories
SESSION_DIR: Path = _PROJECT_ROOT / "data" / "sessions"
SESSION_DIR.mkdir(parents=True, exist_ok=True)
