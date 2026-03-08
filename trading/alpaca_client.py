"""
trading/alpaca_client.py
------------------------
Thin wrapper around the Alpaca REST client.

Responsibilities:
  - Initialise the authenticated REST client once
  - Expose helper methods for account info and order placement
  - All other modules import `get_client()` instead of building
    their own connection, keeping credentials in one place.
"""

import alpaca_trade_api as tradeapi
from alpaca_trade_api.rest import REST

from config import settings
from utils.logger import get_logger

logger = get_logger(__name__)

# Module-level singleton so we only authenticate once per process
_client: REST | None = None


def get_client() -> REST:
    """
    Return the singleton Alpaca REST client, creating it on first call.

    Returns
    -------
    alpaca_trade_api.REST
        Authenticated client pointed at the configured base URL.
    """
    global _client
    if _client is None:
        logger.info("Initialising Alpaca REST client ...")
        _client = tradeapi.REST(
            key_id=settings.APCA_API_KEY_ID,
            secret_key=settings.APCA_API_SECRET_KEY,
            base_url=settings.APCA_API_BASE_URL,
            api_version="v2",
        )
        # Verify connectivity with a lightweight account call
        account = _client.get_account()
        logger.info(
            "Connected to Alpaca. Account status: %s | "
            "Buying power: $%s",
            account.status,
            account.buying_power,
        )
    return _client


def get_account_info() -> dict:
    """
    Return a summary dict of the current paper-trading account.

    Returns
    -------
    dict with keys: status, buying_power, portfolio_value, equity
    """
    client = get_client()
    acct = client.get_account()
    return {
        "status": acct.status,
        "buying_power": float(acct.buying_power),
        "portfolio_value": float(acct.portfolio_value),
        "equity": float(acct.equity),
    }
