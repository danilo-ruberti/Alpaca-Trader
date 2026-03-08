"""
trading/portfolio.py
--------------------
Read-only portfolio and position queries.

Responsibilities:
  - Return the current position for a symbol (qty, side, cost basis)
  - Return account-level equity and buying power
  - Provide a simple is_flat / is_long / is_short check

All data comes from the Alpaca REST API — no local state is maintained here.
"""

from __future__ import annotations

from trading.alpaca_client import get_client
from utils.logger import get_logger

logger = get_logger(__name__)


# ---------------------------------------------------------------------------
# Position helpers
# ---------------------------------------------------------------------------

def get_position(symbol: str) -> dict | None:
    """
    Return position details for the given symbol, or None if flat.

    Keys (when not None):
        symbol, qty, side, avg_entry_price, market_value, unrealized_pl
    """
    client = get_client()
    try:
        pos = client.get_position(symbol)
        return {
            "symbol": pos.symbol,
            "qty": int(pos.qty),
            "side": pos.side,                          # "long" | "short"
            "avg_entry_price": float(pos.avg_entry_price),
            "market_value": float(pos.market_value),
            "unrealized_pl": float(pos.unrealized_pl),
        }
    except Exception:
        # Alpaca raises if no position exists — treat as flat
        return None


def is_flat(symbol: str) -> bool:
    """Return True if we hold no position in the symbol."""
    return get_position(symbol) is None


def is_long(symbol: str) -> bool:
    """Return True if we are long the symbol."""
    pos = get_position(symbol)
    return pos is not None and pos["side"] == "long"


def is_short(symbol: str) -> bool:
    """Return True if we are short the symbol."""
    pos = get_position(symbol)
    return pos is not None and pos["side"] == "short"


# ---------------------------------------------------------------------------
# Account helpers
# ---------------------------------------------------------------------------

def get_account_snapshot() -> dict:
    """
    Return a lightweight account summary.

    Keys: equity, buying_power, portfolio_value
    """
    client = get_client()
    acct = client.get_account()
    return {
        "equity": float(acct.equity),
        "buying_power": float(acct.buying_power),
        "portfolio_value": float(acct.portfolio_value),
    }


def flatten_position(symbol: str) -> object | None:
    """
    Submit a market order to close the entire position in symbol.

    Returns the order object or None if already flat.
    """
    pos = get_position(symbol)
    if pos is None:
        logger.info("Already flat in %s — nothing to flatten.", symbol)
        return None

    from trading.order_manager import submit_market_order
    close_side = "sell" if pos["side"] == "long" else "buy"
    logger.info(
        "Flattening %s position: %s %d shares.",
        symbol, close_side.upper(), abs(pos["qty"]),
    )
    return submit_market_order(symbol, abs(pos["qty"]), close_side)
