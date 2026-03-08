"""
main.py
-------
Unified entry point for the Alpaca paper-trading system.

Modes
-----
  historical  Download and cache daily OHLCV data (default)
  eda         Run exploratory analysis on cached / freshly fetched data
  live        Start the real-time minute-bar trading loop

Usage
-----
  python main.py                    # historical mode (backward-compatible)
  python main.py --mode historical
  python main.py --mode eda
  python main.py --mode live
"""

import argparse
import sys

from config import settings
from trading.alpaca_client import get_account_info
from utils.logger import get_logger

logger = get_logger(__name__)


# ---------------------------------------------------------------------------
# Mode handlers
# ---------------------------------------------------------------------------

def run_historical() -> None:
    """Download and save 1 year of daily bars for the default symbol."""
    from trading.data_fetcher import fetch_bars
    from trading.data_storage import load, list_saved_symbols, save

    symbol = settings.LIVE_SYMBOL   # reuse the configured symbol

    cached = list_saved_symbols()
    if symbol in cached:
        logger.info("Cached daily data found for %s — loading from disk.", symbol)
        df = load(symbol)
    else:
        logger.info("Fetching 1 year of daily data for %s ...", symbol)
        df = fetch_bars(
            symbol=symbol,
            timeframe=settings.DEFAULT_TIMEFRAME,
            lookback_days=settings.DEFAULT_LOOKBACK_DAYS,
        )
        if df.empty:
            logger.error("No data returned for %s. Aborting.", symbol)
            sys.exit(1)
        save(df, symbol, fmt="csv")

    logger.info("Historical data ready: %d rows for %s.", len(df), symbol)


def run_eda() -> None:
    """Load cached daily data and run the full EDA pipeline."""
    from trading.data_fetcher import fetch_bars
    from trading.data_storage import load, list_saved_symbols, save
    from analysis.exploratory_analysis import run_eda as _eda

    symbol = settings.LIVE_SYMBOL

    cached = list_saved_symbols()
    if symbol in cached:
        df = load(symbol)
    else:
        logger.info("No cached data — fetching for EDA ...")
        df = fetch_bars(symbol=symbol, timeframe=settings.DEFAULT_TIMEFRAME,
                        lookback_days=settings.DEFAULT_LOOKBACK_DAYS)
        if not df.empty:
            save(df, symbol, fmt="csv")

    _eda(df, symbol)
    logger.info("EDA complete. Charts saved to data/plots/")


def run_live() -> None:
    """Start the real-time minute-bar trading loop."""
    from trading.live_loop import run_live_loop
    run_live_loop()


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

_MODES = {
    "historical": run_historical,
    "eda": run_eda,
    "live": run_live,
}


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Alpaca paper-trading system",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Examples:\n"
            "  python main.py                    # historical (default)\n"
            "  python main.py --mode eda\n"
            "  python main.py --mode live\n"
        ),
    )
    parser.add_argument(
        "--mode",
        choices=list(_MODES),
        default="historical",
        help="Execution mode (default: historical)",
    )
    args = parser.parse_args()

    logger.info("=" * 60)
    logger.info("  Alpaca Trading System  |  mode=%s", args.mode)
    logger.info("=" * 60)

    # Verify connectivity first regardless of mode
    try:
        account = get_account_info()
        logger.info(
            "Account OK | status=%s | equity=$%.2f | buying_power=$%.2f",
            account["status"],
            account["portfolio_value"],
            account["buying_power"],
        )
    except Exception as exc:
        logger.error("Failed to connect to Alpaca: %s", exc)
        sys.exit(1)

    _MODES[args.mode]()


if __name__ == "__main__":
    main()
