"""
trading/order_manager.py
------------------------
Centralised order placement and cancellation.

Responsibilities:
  - Submit market orders (buy / sell)
  - Cancel all open orders for a symbol
  - List open orders for a symbol
  - Prevent duplicate submissions

All order actions are logged for audit purposes.
"""

from __future__ import annotations

from trading.alpaca_client import get_client
from utils.logger import get_logger

logger = get_logger(__name__)


# ---------------------------------------------------------------------------
# Query helpers
# ---------------------------------------------------------------------------

def get_open_orders(symbol: str) -> list:
    """
    Return a list of open orders for the given symbol.
    """
    client = get_client()
    orders = client.list_orders(status="open", symbols=[symbol])
    return list(orders)


def has_open_order(symbol: str) -> bool:
    """Return True if there is at least one open order for the symbol."""
    return len(get_open_orders(symbol)) > 0


# ---------------------------------------------------------------------------
# Order submission
# ---------------------------------------------------------------------------

def submit_market_order(
    symbol: str,
    qty: int,
    side: str,                      # "buy" | "sell"
    time_in_force: str = "day",
) -> object | None:
    """
    Submit a market order.

    Parameters
    ----------
    symbol        : ticker, e.g. "AAPL"
    qty           : number of whole shares
    side          : "buy" or "sell"
    time_in_force : "day" (default) — expires at market close

    Returns
    -------
    Alpaca Order object, or None if submission was blocked.
    """
    if qty <= 0:
        logger.warning("Order rejected: qty must be > 0, got %d.", qty)
        return None

    if side not in ("buy", "sell"):
        logger.warning("Order rejected: side must be 'buy' or 'sell', got '%s'.", side)
        return None

    # Guard: do not submit if there is already an open order for this symbol
    if has_open_order(symbol):
        logger.warning(
            "Order blocked: open order already exists for %s. "
            "Wait for it to fill or cancel first.",
            symbol,
        )
        return None

    client = get_client()
    try:
        order = client.submit_order(
            symbol=symbol,
            qty=qty,
            side=side,
            type="market",
            time_in_force=time_in_force,
        )
        logger.info(
            "Order submitted | id=%s | %s %d %s @ market | tif=%s",
            order.id, side.upper(), qty, symbol, time_in_force,
        )
        return order

    except Exception as exc:
        logger.error("Order submission failed for %s: %s", symbol, exc)
        return None


# ---------------------------------------------------------------------------
# Cancellation
# ---------------------------------------------------------------------------

def cancel_open_orders(symbol: str) -> int:
    """
    Cancel all open orders for the given symbol.

    Returns
    -------
    Number of orders cancelled.
    """
    orders = get_open_orders(symbol)
    client = get_client()
    cancelled = 0
    for order in orders:
        try:
            client.cancel_order(order.id)
            logger.info("Cancelled order %s for %s.", order.id, symbol)
            cancelled += 1
        except Exception as exc:
            logger.warning("Failed to cancel order %s: %s", order.id, exc)
    return cancelled
