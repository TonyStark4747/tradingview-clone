from flask import Flask, jsonify
from flask_cors import CORS
import MetaTrader5 as mt5
import os
import pandas as pd
import numpy as np
from datetime import datetime
import threading
import time

app = Flask(__name__)
CORS(app)

# MT5 Configuration
MT5_LOGIN = int(os.environ.get('MT5_LOGIN', '0'))
MT5_PASSWORD = os.environ.get('MT5_PASSWORD', '')
MT5_SERVER = os.environ.get('MT5_SERVER', 'DemoBroker-MT5')
SYMBOL = 'GOLD'

# Global data storage
df = None
sr_data = None
data_lock = threading.Lock()

#------------------------------------------------------------------------------
# Support & Resistance Indicator - 100% Pine Script Logic
#------------------------------------------------------------------------------

class SupportResistanceIndicator:
    def __init__(self, detection_length=15, sr_margin=2.0, avoid_false_breakouts=True):
        self.srLN = detection_length
        self.srMR = sr_margin
        self.srFBO = avoid_false_breakouts

    def calculate(self, df):
        """Bar-by-bar processing exactly like Pine Script"""
        df = df.copy().reset_index(drop=True)
        n = len(df)

        # Rolling calculations
        df['pHST'] = df['high'].rolling(window=self.srLN, min_periods=1).max()
        df['pLST'] = df['low'].rolling(window=self.srLN, min_periods=1).min()

        R = []  # Resistance
        S = []  # Support
        breakouts = []

        # Process bar by bar
        for i in range(self.srLN * 2, n):
            # Check pivot high
            pivot_high_val = self._check_pivot_high(df, i, self.srLN)
            if pivot_high_val is not None:
                pp_h = pivot_high_val
                pp_h_idx = i - self.srLN

                pHST = df.loc[i, 'pHST']
                pLST = df.loc[i, 'pLST']
                margin = (pHST - pLST) / pHST if pHST > 0 else 0.01

                zone_top = pp_h
                zone_bottom = pp_h * (1 - margin * 0.17 * self.srMR)
                trigger_price = zone_top * (1 + margin * 0.17) if self.srFBO else zone_top

                add_new = True
                if len(R) > 0:
                    if not (pp_h < R[0]['bottom'] * (1 - R[0]['margin'] * 0.17 * self.srMR) or 
                            pp_h > R[0]['top'] * (1 + R[0]['margin'] * 0.17 * self.srMR)):
                        R[0]['end_bar'] = i
                        add_new = False

                if add_new:
                    R.insert(0, {
                        'start_idx': pp_h_idx,
                        'end_bar': i,
                        'price': pp_h,
                        'top': zone_top,
                        'bottom': zone_bottom,
                        'margin': margin,
                        'broken': False,
                        'trigger_price': trigger_price
                    })

            # Check pivot low
            pivot_low_val = self._check_pivot_low(df, i, self.srLN)
            if pivot_low_val is not None:
                pp_l = pivot_low_val
                pp_l_idx = i - self.srLN

                pHST = df.loc[i, 'pHST']
                pLST = df.loc[i, 'pLST']
                margin = (pHST - pLST) / pHST if pHST > 0 else 0.01

                zone_top = pp_l * (1 + margin * 0.17 * self.srMR)
                zone_bottom = pp_l
                trigger_price = zone_bottom * (1 - margin * 0.17) if self.srFBO else zone_bottom

                add_new = True
                if len(S) > 0:
                    if not (pp_l < S[0]['bottom'] * (1 - S[0]['margin'] * 0.17 * self.srMR) or 
                            pp_l > S[0]['top'] * (1 + S[0]['margin'] * 0.17 * self.srMR)):
                        S[0]['end_bar'] = i
                        add_new = False

                if add_new:
                    S.insert(0, {
                        'start_idx': pp_l_idx,
                        'end_bar': i,
                        'price': pp_l,
                        'top': zone_top,
                        'bottom': zone_bottom,
                        'margin': margin,
                        'broken': False,
                        'trigger_price': trigger_price
                    })

            # Check resistance breakouts
            if len(R) > 0 and i > 0:
                if not R[0]['broken']:
                    close_prev = df.loc[i-1, 'close']
                    high_curr = df.loc[i, 'high']

                    if self.srFBO:
                        if close_prev > R[0]['top'] * (1 + R[0]['margin'] * 0.17):
                            R[0]['broken'] = True
                            R[0]['end_bar'] = i - 1
                            breakouts.append({'idx': i - 1, 'type': 'bullish', 'level': R[0]['price']})
                    else:
                        if close_prev > R[0]['top']:
                            R[0]['broken'] = True
                            R[0]['end_bar'] = i - 1
                            breakouts.append({'idx': i - 1, 'type': 'bullish', 'level': R[0]['price']})

                    if not R[0]['broken'] and high_curr > R[0]['bottom'] * (1 - R[0]['margin'] * 0.17):
                        R[0]['end_bar'] = i

            # Check support breakouts
            if len(S) > 0 and i > 0:
                if not S[0]['broken']:
                    close_prev = df.loc[i-1, 'close']
                    low_curr = df.loc[i, 'low']

                    if self.srFBO:
                        if close_prev < S[0]['bottom'] * (1 - S[0]['margin'] * 0.17):
                            S[0]['broken'] = True
                            S[0]['end_bar'] = i - 1
                            breakouts.append({'idx': i - 1, 'type': 'bearish', 'level': S[0]['price']})
                    else:
                        if close_prev < S[0]['bottom']:
                            S[0]['broken'] = True
                            S[0]['end_bar'] = i - 1
                            breakouts.append({'idx': i - 1, 'type': 'bearish', 'level': S[0]['price']})

                    if not S[0]['broken'] and low_curr < S[0]['top'] * (1 + S[0]['margin'] * 0.17):
                        S[0]['end_bar'] = i

        return {'resistance': R, 'support': S, 'breakouts': breakouts}

    def _check_pivot_high(self, df, i, period):
        if i < period * 2:
            return None
        pivot_idx = i - period
        pivot_val = df.loc[pivot_idx, 'high']
        for j in range(pivot_idx - period, pivot_idx + period + 1):
            if j != pivot_idx and df.loc[j, 'high'] >= pivot_val:
                return None
        return pivot_val

    def _check_pivot_low(self, df, i, period):
        if i < period * 2:
            return None
        pivot_idx = i - period
        pivot_val = df.loc[pivot_idx, 'low']
        for j in range(pivot_idx - period, pivot_idx + period + 1):
            if j != pivot_idx and df.loc[j, 'low'] <= pivot_val:
                return None
        return pivot_val

#------------------------------------------------------------------------------
# MT5 Data Fetcher
#------------------------------------------------------------------------------

def fetch_mt5_data():
    """Fetch M1 data from MT5"""
    try:
        # Get last 1000 M1 bars (about 16 hours)
        rates = mt5.copy_rates_from_pos(SYMBOL, mt5.TIMEFRAME_M1, 0, 1000)

        if rates is None or len(rates) == 0:
            print("⚠ No data from MT5")
            return None

        # Convert to DataFrame
        data = pd.DataFrame(rates)

        # Rename columns to match our format
        data = data.rename(columns={
            'time': 'timestamp',
            'open': 'open',
            'high': 'high',
            'low': 'low',
            'close': 'close',
            'tick_volume': 'volume'
        })

        # Select only needed columns
        data = data[['timestamp', 'open', 'high', 'low', 'close', 'volume']].copy()

        return data

    except Exception as e:
        print(f"❌ MT5 fetch error: {e}")
        return None

#------------------------------------------------------------------------------
# Background Update Thread
#------------------------------------------------------------------------------

def update_data():
    """Background thread to fetch and update data every minute"""
    global df, sr_data

    sr_indicator = SupportResistanceIndicator(detection_length=15, sr_margin=2.0)

    while True:
        try:
            print(f"\n[{datetime.now().strftime('%H:%M:%S')}] Fetching from MT5...")

            new_df = fetch_mt5_data()

            if new_df is not None and len(new_df) > 0:
                new_sr_data = sr_indicator.calculate(new_df)

                with data_lock:
                    df = new_df
                    sr_data = new_sr_data

                print(f"✓ Updated - {len(df)} candles | S:{len(sr_data['support'])} R:{len(sr_data['resistance'])} B:{len(sr_data['breakouts'])}")
            else:
                print("⚠ Failed to fetch, keeping previous data")

        except Exception as e:
            print(f"❌ Update error: {e}")

        time.sleep(60)  # Update every 60 seconds

#------------------------------------------------------------------------------
# Initialize MT5
#------------------------------------------------------------------------------

print("Initializing MT5 connection...")
if not mt5.initialize():
    print("❌ MT5 initialize failed!")
    exit(1)

if not mt5.login(MT5_LOGIN, password=MT5_PASSWORD, server=MT5_SERVER):
    print(f"❌ MT5 login failed: {mt5.last_error()}")
    mt5.shutdown()
    exit(1)

# Enable symbol
symbol_info = mt5.symbol_info(SYMBOL)
if symbol_info is None:
    print(f"❌ {SYMBOL} not found!")
    mt5.shutdown()
    exit(1)

if not symbol_info.visible:
    if not mt5.symbol_select(SYMBOL, True):
        print(f"❌ Failed to enable {SYMBOL}")
        mt5.shutdown()
        exit(1)

print(f"✓ MT5 connected - {SYMBOL} ready")

# Initial data load
print("\nLoading initial data...")
df = fetch_mt5_data()
if df is not None:
    sr_indicator = SupportResistanceIndicator(detection_length=15, sr_margin=2.0)
    sr_data = sr_indicator.calculate(df)
    print(f"✓ Initial load: {len(df)} candles")
else:
    print("❌ Failed initial load")
    df = pd.DataFrame()
    sr_data = {'resistance': [], 'support': [], 'breakouts': []}

# Start background updater
update_thread = threading.Thread(target=update_data, daemon=True)
update_thread.start()
print("✓ Background updater started")

#------------------------------------------------------------------------------
# Web Routes
#------------------------------------------------------------------------------

@app.route('/')
def index():
    return """
<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <title>EURUSD M1 - Live MT5 Data</title>
    <script src="https://unpkg.com/lightweight-charts@4.1.0/dist/lightweight-charts.standalone.production.js"></script>
    <style>
        body { margin: 0; font-family: Arial, sans-serif; background: #131722; overflow: hidden; }
        #container { width: 100vw; height: 100vh; position: relative; overflow: hidden; }
        #chart { width: 100%; height: 100%; }
        #info { position: absolute; top: 10px; left: 10px; color: #fff; font-size: 13px; 
                background: rgba(0,0,0,0.8); padding: 10px; border-radius: 5px; z-index: 100; 
                line-height: 1.6; }
        .live-badge { color: #0f0; font-weight: bold; animation: pulse 2s infinite; }
        @keyframes pulse { 0%, 100% { opacity: 1; } 50% { opacity: 0.5; } }
        ::-webkit-scrollbar { display: none; }
        * { -ms-overflow-style: none; scrollbar-width: none; }
    </style>
</head>
<body>
    <div id="container">
        <div id="info">Loading...</div>
        <div id="chart"></div>
    </div>

    <script>
        const chart = LightweightCharts.createChart(document.getElementById('chart'), {
            layout: { background: { color: '#131722' }, textColor: '#d1d4dc' },
            grid: { vertLines: { color: '#1e222d' }, horzLines: { color: '#1e222d' } },
            width: window.innerWidth,
            height: window.innerHeight,
            timeScale: { timeVisible: true, secondsVisible: false }
        });

        const candlestickSeries = chart.addCandlestickSeries({
            upColor: '#089981', downColor: '#f23645',
            borderVisible: false,
            wickUpColor: '#089981', wickDownColor: '#f23645'
        });

        let allSeries = [];

        function loadData() {
            fetch('/api/history')
                .then(r => r.json())
                .then(data => {
                    candlestickSeries.setData(data.candles);

                    const now = new Date();
                    document.getElementById('info').innerHTML = 
                        `<strong>EURUSD M1</strong> <span class="live-badge">● LIVE</span><br>` +
                        `MT5 - XMGlobal<br>` +
                        `Updated: ${now.toLocaleTimeString()}<br>` +
                        `Candles: ${data.candles.length}<br>` +
                        `<span style="color:#089981">■</span> Support: ${data.sr_info.support}<br>` +
                        `<span style="color:#f23645">■</span> Resistance: ${data.sr_info.resistance}<br>` +
                        `<span style="color:#fff">▲</span> Breakouts: ${data.sr_info.breakouts}`;

                    // Clear old series
                    allSeries.forEach(s => chart.removeSeries(s));
                    allSeries = [];

                    // Draw S/R levels
                    fetch('/api/sr-levels')
                        .then(r => r.json())
                        .then(sr => {
                            // Support lines
                            sr.support.forEach(level => {
                                const isActive = !level.broken;

                                const lineSeries = chart.addLineSeries({
                                    color: '#089981',
                                    lineWidth: 2,
                                    priceLineVisible: false,
                                    lastValueVisible: isActive,
                                    crosshairMarkerVisible: false
                                });
                                allSeries.push(lineSeries);

                                const lineData = [];
                                for (let i = level.start_idx; i <= level.end_bar; i++) {
                                    if (data.candles[i]) {
                                        lineData.push({
                                            time: data.candles[i].time,
                                            value: level.price
                                        });
                                    }
                                }
                                lineSeries.setData(lineData);

                                if (isActive) {
                                    const triggerLine = chart.addLineSeries({
                                        color: '#089981',
                                        lineWidth: 1,
                                        lineStyle: 2,
                                        priceLineVisible: false,
                                        lastValueVisible: true,
                                        crosshairMarkerVisible: false
                                    });
                                    allSeries.push(triggerLine);

                                    const triggerData = [];
                                    for (let i = level.start_idx; i <= level.end_bar; i++) {
                                        if (data.candles[i]) {
                                            triggerData.push({
                                                time: data.candles[i].time,
                                                value: level.trigger_price
                                            });
                                        }
                                    }
                                    triggerLine.setData(triggerData);
                                }
                            });

                            // Resistance lines
                            sr.resistance.forEach(level => {
                                const isActive = !level.broken;

                                const lineSeries = chart.addLineSeries({
                                    color: '#f23645',
                                    lineWidth: 2,
                                    priceLineVisible: false,
                                    lastValueVisible: isActive,
                                    crosshairMarkerVisible: false
                                });
                                allSeries.push(lineSeries);

                                const lineData = [];
                                for (let i = level.start_idx; i <= level.end_bar; i++) {
                                    if (data.candles[i]) {
                                        lineData.push({
                                            time: data.candles[i].time,
                                            value: level.price
                                        });
                                    }
                                }
                                lineSeries.setData(lineData);

                                if (isActive) {
                                    const triggerLine = chart.addLineSeries({
                                        color: '#f23645',
                                        lineWidth: 1,
                                        lineStyle: 2,
                                        priceLineVisible: false,
                                        lastValueVisible: true,
                                        crosshairMarkerVisible: false
                                    });
                                    allSeries.push(triggerLine);

                                    const triggerData = [];
                                    for (let i = level.start_idx; i <= level.end_bar; i++) {
                                        if (data.candles[i]) {
                                            triggerData.push({
                                                time: data.candles[i].time,
                                                value: level.trigger_price
                                            });
                                        }
                                    }
                                    triggerLine.setData(triggerData);
                                }
                            });

                            // Breakout markers
                            const markers = [];
                            sr.breakouts.forEach(bo => {
                                if (data.candles[bo.idx]) {
                                    markers.push({
                                        time: data.candles[bo.idx].time,
                                        position: bo.type === 'bullish' ? 'belowBar' : 'aboveBar',
                                        color: bo.type === 'bullish' ? '#089981' : '#f23645',
                                        shape: bo.type === 'bullish' ? 'arrowUp' : 'arrowDown',
                                        text: 'B',
                                        size: 1
                                    });
                                }
                            });
                            candlestickSeries.setMarkers(markers);
                        });
                });
        }

        // Initial load
        loadData();

        // Auto-refresh every 60 seconds
        setInterval(loadData, 60000);

        window.addEventListener('resize', () => {
            chart.resize(window.innerWidth, window.innerHeight);
        });
    </script>
</body>
</html>
    """

@app.route('/api/history')
def history():
    with data_lock:
        if df is None or len(df) == 0:
            return jsonify({'candles': [], 'sr_info': {'support': 0, 'resistance': 0, 'breakouts': 0}})

        candles = []
        for _, row in df.iterrows():
            candles.append({
                'time': int(row['timestamp']),
                'open': float(row['open']),
                'high': float(row['high']),
                'low': float(row['low']),
                'close': float(row['close'])
            })

        return jsonify({
            'candles': candles,
            'sr_info': {
                'support': len(sr_data['support']),
                'resistance': len(sr_data['resistance']),
                'breakouts': len(sr_data['breakouts'])
            }
        })

@app.route('/api/sr-levels')
def sr_levels():
    with data_lock:
        return jsonify({
            'support': sr_data['support'] if sr_data else [],
            'resistance': sr_data['resistance'] if sr_data else [],
            'breakouts': sr_data['breakouts'] if sr_data else []
        })

if __name__ == '__main__':
    print("\n" + "="*60)
    print("🚀 LIVE MT5 SERVER STARTING")
    print("="*60)
    print(f"📊 Chart: http://localhost:5000")
    print(f"🔄 Auto-updates: Every 60 seconds")
    print(f"📡 Data source: MT5 ({SYMBOL})")
    print(f"🖥  Server: {MT5_SERVER}")
    print("="*60 + "\n")
    app.run(debug=False, port=5000, threaded=True)
