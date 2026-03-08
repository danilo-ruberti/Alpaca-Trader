# Alpaca Paper Trading System

Algorithmic paper trading system for VOO using Alpaca Markets, built for a graduate data science trading competition.

---

## Why VOO

VOO (Vanguard S&P 500 ETF) tracks the S&P 500, is highly liquid, has tight spreads, and moves predictably — making it ideal for testing a momentum strategy without the noise of individual stocks.

---

## How It Works

At market open, `main.py --mode live` connects to Alpaca, loads recent 1-minute bars, and runs a loop. Every completed minute bar triggers the strategy, which checks if SMA5 crossed above or below SMA20. If it did and we don't already have a position or open order, it submits a market order. At shutdown it cancels any open orders and optionally flattens the position.

---

## Files

**`main.py`** — entry point, run with `--mode historical`, `--mode eda`, or `--mode live`.

**`config/settings.py`** — loads API keys from `.env` and sets defaults like symbol, MA windows, and order size.

**`trading/alpaca_client.py`** — connects to Alpaca and returns a single shared API client.

**`trading/data_fetcher.py`** — fetches OHLCV bars from Alpaca for any symbol and timeframe.

**`trading/data_storage.py`** — saves and loads bar data as CSV on disk.

**`trading/indicators.py`** — functions for SMA, EMA, RSI, MACD, and Bollinger Bands.

**`trading/strategy_base.py`** — abstract base class every strategy must implement.

**`trading/strategies/moving_average_cross.py`** — the live strategy: buy when SMA5 crosses above SMA20, sell when it crosses below.

**`trading/market_clock.py`** — checks if the market is open and sleeps until the next completed minute bar.

**`trading/order_manager.py`** — submits and cancels market orders, blocks duplicates.

**`trading/portfolio.py`** — reads current position and account balance from Alpaca.

**`trading/live_loop.py`** — the minute-by-minute execution engine that ties everything together.

**`trading/session_recorder.py`** — writes every bar, signal, and trade to CSV for review.

**`analysis/exploratory_analysis.py`** — generates price, moving average, and return distribution plots.

**`utils/logger.py`** — shared logger that writes to console and `logs/trading.log`.

---

## Notebooks (`jupyter/`)

**`pre_market.ipynb`** — run before open: account balance, daily chart with SMA + RSI, last session's final minutes.

**`post_market.ipynb`** — run after close: trade log, intraday chart with buy/sell markers, signal breakdown, day return.

**`historical_analysis.ipynb`** — 1-year daily data: price trends, return stats, crossover signal replay, strategy vs buy-and-hold.

---

## Run

```bash
python main.py --mode live        # start trading
python main.py --mode eda         # charts and stats
python main.py --mode historical  # download data
```

API keys go in `.env` — never in code.
