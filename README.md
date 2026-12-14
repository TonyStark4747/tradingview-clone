# TradingView Clone — MetaTrader 5 Market Chart Dashboard

A Python-based **TradingView-style charting dashboard** for displaying GOLD/XAUUSD market data from MetaTrader 5 with interactive candlesticks, moving averages, support and resistance zones, and breakout markers.


## Demo

![TradingView clone GOLD H4 chart with EMA signals](demo.png)

The demo shows a dark TradingView-style GOLD chart with candlesticks, EMA 10/EMA 20 overlays, and buy/sell signal markers.

## Project overview

This project recreates a lightweight TradingView-like market analysis interface using:

- Python and Flask
- MetaTrader 5 market data
- Pandas and NumPy data processing
- Lightweight Charts for interactive browser charts
- M1 and H4-style market visualization
- Automated pivot-based support and resistance detection
- Bullish and bearish breakout identification
- Background data refresh for live-style updates

## Features

- TradingView-inspired dark candlestick chart
- GOLD/XAUUSD market visualization
- MetaTrader 5 data source
- Historical OHLC and tick-volume data
- EMA overlays and chart signals
- Automatic support zone detection
- Automatic resistance zone detection
- Pivot high and pivot low analysis
- False-breakout filtering with configurable margins
- Bullish resistance-breakout markers
- Bearish support-breakdown markers
- Flask API endpoints for chart and indicator data
- Lightweight Charts browser interface
- Background refresh every 60 seconds
- CSV-to-chart data preparation utility
- Breakout/breakdown price adjustment helper for prop-firm workflows

## Architecture

```text
MetaTrader 5 or prepared CSV data
              │
              ▼
      Python data processing
              │
              ├── OHLC candles
              ├── Support/resistance zones
              └── Breakout signals
              │
              ▼
       Flask API + chart UI
              │
              ▼
    TradingView-style web dashboard
```

## Project files

| File | Purpose |
| --- | --- |
| `MT5-tradingview.py` | Flask dashboard using live MetaTrader 5 data |
| `udf_server.py` | Flask server using prepared CSV market data |
| `tradingview.py` | Converts raw market data into chart-ready CSV format |
| `chart.html` | Standalone Lightweight Charts frontend |
| `test.py` | Breakout/breakdown price adjustment calculator |
| `gold_m1_prepared.csv` | Prepared GOLD one-minute sample data |
| `demo.png` | Dashboard preview image |

## Technology stack

`Python` · `Flask` · `MetaTrader 5` · `Pandas` · `NumPy` · `Lightweight Charts` · `JavaScript` · `HTML` · `CSS`

## Installation

```bash
python -m venv .venv
source .venv/bin/activate
pip install flask flask-cors MetaTrader5 pandas numpy
```

On Windows PowerShell:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install flask flask-cors MetaTrader5 pandas numpy
```

MetaTrader 5 must be installed and available when using the live MT5 dashboard.

## Secure configuration

Use environment variables instead of hardcoded credentials:

```python
import os

MT5_LOGIN = int(os.environ["MT5_LOGIN"])
MT5_PASSWORD = os.environ["MT5_PASSWORD"]
MT5_SERVER = os.environ["MT5_SERVER"]
```

Example configuration:

```powershell
$env:MT5_LOGIN="YOUR_DEMO_ACCOUNT"
$env:MT5_PASSWORD="YOUR_LOCAL_SECRET"
$env:MT5_SERVER="YOUR_DEMO_SERVER"
python MT5-tradingview.py
```

Use a demo account while testing. This project is for market visualization and research; it is not investment advice and does not guarantee trading results.

## Support and resistance logic

The indicator processes candles bar by bar and:

1. Finds pivot highs and pivot lows.
2. Builds resistance and support zones around those pivots.
3. Merges nearby levels into zones.
4. Applies a configurable margin to reduce false breakouts.
5. Marks bullish breaks above resistance.
6. Marks bearish breaks below support.
7. Exposes calculated levels and breakouts to the chart frontend.

Default settings include a 15-bar detection length, a 2.0 support/resistance margin, and false-breakout filtering.

## Data options

### Live MetaTrader 5 data

Use `MT5-tradingview.py` with a configured MetaTrader 5 terminal and authorized demo account.

### Prepared CSV data

Use `tradingview.py` to convert raw tab-separated market data into chart-ready CSV format, then serve it with `udf_server.py`.

The public sample data should contain no private account information or broker-specific credentials.


## SEO keywords

TradingView clone, MetaTrader 5 chart, MT5 dashboard, GOLD chart, XAUUSD analysis, Python trading dashboard, Flask trading app, candlestick chart, support resistance indicator, breakout detection, forex charting, stock market dashboard, Lightweight Charts, financial data visualization, technical analysis Python, live market data, OHLC chart, EMA indicator, pivot high, pivot low.

## License

Add a license before accepting contributions or redistributing the project.
