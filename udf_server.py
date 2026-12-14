from flask import Flask, jsonify, request
from flask_cors import CORS
import pandas as pd
import numpy as np
from datetime import datetime

app = Flask(__name__)
CORS(app)

# Load your prepared data
df = pd.read_csv('gold_m1_prepared.csv')
print(f"✓ Loaded {len(df)} candles from CSV")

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

        # Rolling calculations for each bar
        df['pHST'] = df['high'].rolling(window=self.srLN, min_periods=1).max()
        df['pLST'] = df['low'].rolling(window=self.srLN, min_periods=1).min()

        # Storage arrays (like Pine Script vars)
        R = []  # Resistance array
        S = []  # Support array
        breakouts = []

        # Pivot point state
        pp_h = None
        pp_h_idx = None
        pp_l = None
        pp_l_idx = None

        # Process bar by bar
        for i in range(self.srLN * 2, n):
            current_bar = i

            # Find pivot high at this bar
            pivot_high_val = self._check_pivot_high(df, i, self.srLN)
            if pivot_high_val is not None:
                pp_h = pivot_high_val
                pp_h_idx = i - self.srLN  # Pivot is srLN bars back

                pHST = df.loc[i, 'pHST']
                pLST = df.loc[i, 'pLST']
                margin = (pHST - pLST) / pHST if pHST > 0 else 0.01

                # Resistance zone
                zone_top = pp_h
                zone_bottom = pp_h * (1 - margin * 0.17 * self.srMR)

                # Calculate trigger price (breakout level)
                trigger_price = zone_top * (1 + margin * 0.17) if self.srFBO else zone_top

                # Check if new level or extension
                add_new = True
                if len(R) > 0:
                    lR = R[0]  # Latest resistance
                    # Check if within existing zone
                    if not (pp_h < lR['bottom'] * (1 - lR['margin'] * 0.17 * self.srMR) or 
                            pp_h > lR['top'] * (1 + lR['margin'] * 0.17 * self.srMR)):
                        # Extend existing level
                        lR['end_bar'] = current_bar
                        add_new = False
                    else:
                        # Check second level if exists
                        if len(R) > 1:
                            lRt = R[1]
                            if not (pp_h < lRt['bottom'] * (1 - lRt['margin'] * 0.17 * self.srMR) or 
                                    pp_h > lRt['top'] * (1 + lRt['margin'] * 0.17 * self.srMR)):
                                lRt['end_bar'] = current_bar
                                add_new = False

                if add_new:
                    R.insert(0, {  # unshift = insert at beginning
                        'start_idx': pp_h_idx,
                        'end_bar': current_bar,
                        'price': pp_h,
                        'top': zone_top,
                        'bottom': zone_bottom,
                        'margin': margin,
                        'broken': False,
                        'trigger_price': trigger_price
                    })

            # Find pivot low at this bar
            pivot_low_val = self._check_pivot_low(df, i, self.srLN)
            if pivot_low_val is not None:
                pp_l = pivot_low_val
                pp_l_idx = i - self.srLN

                pHST = df.loc[i, 'pHST']
                pLST = df.loc[i, 'pLST']
                margin = (pHST - pLST) / pHST if pHST > 0 else 0.01

                # Support zone
                zone_top = pp_l * (1 + margin * 0.17 * self.srMR)
                zone_bottom = pp_l

                # Calculate trigger price (breakout level)
                trigger_price = zone_bottom * (1 - margin * 0.17) if self.srFBO else zone_bottom

                # Check if new level or extension
                add_new = True
                if len(S) > 0:
                    lS = S[0]
                    if not (pp_l < lS['bottom'] * (1 - lS['margin'] * 0.17 * self.srMR) or 
                            pp_l > lS['top'] * (1 + lS['margin'] * 0.17 * self.srMR)):
                        lS['end_bar'] = current_bar
                        add_new = False
                    else:
                        if len(S) > 1:
                            lSt = S[1]
                            if not (pp_l < lSt['bottom'] * (1 - lSt['margin'] * 0.17 * self.srMR) or 
                                    pp_l > lSt['top'] * (1 + lSt['margin'] * 0.17 * self.srMR)):
                                lSt['end_bar'] = current_bar
                                add_new = False

                if add_new:
                    S.insert(0, {
                        'start_idx': pp_l_idx,
                        'end_bar': current_bar,
                        'price': pp_l,
                        'top': zone_top,
                        'bottom': zone_bottom,
                        'margin': margin,
                        'broken': False,
                        'trigger_price': trigger_price
                    })

            # Check for resistance breakouts (bullish)
            if len(R) > 0 and i > 0:
                lR = R[0]
                if not lR['broken']:
                    close_prev = df.loc[i-1, 'close']
                    high_curr = df.loc[i, 'high']

                    # Breakout condition
                    if self.srFBO:
                        # Avoid false breakouts - close above top + margin
                        if close_prev > lR['top'] * (1 + lR['margin'] * 0.17):
                            lR['broken'] = True
                            lR['end_bar'] = i - 1
                            breakouts.append({
                                'idx': i - 1,
                                'type': 'bullish',
                                'level': lR['price']
                            })
                    else:
                        # Standard breakout - close above top
                        if close_prev > lR['top']:
                            lR['broken'] = True
                            lR['end_bar'] = i - 1
                            breakouts.append({
                                'idx': i - 1,
                                'type': 'bullish',
                                'level': lR['price']
                            })

                    # Extend line if touched
                    if not lR['broken'] and high_curr > lR['bottom'] * (1 - lR['margin'] * 0.17):
                        lR['end_bar'] = i

            # Check for support breakouts (bearish)
            if len(S) > 0 and i > 0:
                lS = S[0]
                if not lS['broken']:
                    close_prev = df.loc[i-1, 'close']
                    low_curr = df.loc[i, 'low']

                    # Breakout condition
                    if self.srFBO:
                        # Avoid false breakouts - close below bottom - margin
                        if close_prev < lS['bottom'] * (1 - lS['margin'] * 0.17):
                            lS['broken'] = True
                            lS['end_bar'] = i - 1
                            breakouts.append({
                                'idx': i - 1,
                                'type': 'bearish',
                                'level': lS['price']
                            })
                    else:
                        # Standard breakout - close below bottom
                        if close_prev < lS['bottom']:
                            lS['broken'] = True
                            lS['end_bar'] = i - 1
                            breakouts.append({
                                'idx': i - 1,
                                'type': 'bearish',
                                'level': lS['price']
                            })

                    # Extend line if touched
                    if not lS['broken'] and low_curr < lS['top'] * (1 + lS['margin'] * 0.17):
                        lS['end_bar'] = i

        return {
            'resistance': R,
            'support': S,
            'breakouts': breakouts
        }

    def _check_pivot_high(self, df, i, period):
        """Check if bar at (i - period) is a pivot high"""
        if i < period * 2:
            return None

        pivot_idx = i - period
        pivot_val = df.loc[pivot_idx, 'high']

        # Check left and right sides
        for j in range(pivot_idx - period, pivot_idx + period + 1):
            if j != pivot_idx and df.loc[j, 'high'] >= pivot_val:
                return None

        return pivot_val

    def _check_pivot_low(self, df, i, period):
        """Check if bar at (i - period) is a pivot low"""
        if i < period * 2:
            return None

        pivot_idx = i - period
        pivot_val = df.loc[pivot_idx, 'low']

        # Check left and right sides
        for j in range(pivot_idx - period, pivot_idx + period + 1):
            if j != pivot_idx and df.loc[j, 'low'] <= pivot_val:
                return None

        return pivot_val

# Calculate SR indicator
sr_indicator = SupportResistanceIndicator(detection_length=15, sr_margin=2.0)
sr_data = sr_indicator.calculate(df)

print(f"✓ SR Indicator calculated:")
print(f"  - Resistance levels: {len(sr_data['resistance'])}")
print(f"  - Support levels: {len(sr_data['support'])}")
print(f"  - Breakouts detected: {len(sr_data['breakouts'])}")

#------------------------------------------------------------------------------
# Main page - serves the chart
#------------------------------------------------------------------------------

@app.route('/')
def index():
    """Serve the chart HTML"""
    return """
<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <title>XAUUSD M1 - S/R Indicator</title>
    <script src="https://unpkg.com/lightweight-charts@4.1.0/dist/lightweight-charts.standalone.production.js"></script>
    <style>
        body { margin: 0; font-family: Arial, sans-serif; background: #131722; overflow: hidden; }
        #container { width: 100vw; height: 100vh; position: relative; overflow: hidden; }
        #chart { width: 100%; height: 100%; }
        #info { position: absolute; top: 10px; left: 10px; color: #fff; font-size: 13px; 
                background: rgba(0,0,0,0.8); padding: 10px; border-radius: 5px; z-index: 100; 
                line-height: 1.6; }
        /* Hide scrollbars */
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
            timeScale: { timeVisible: true, secondsVisible: false },
            handleScroll: { vertTouchDrag: true },
            handleScale: { axisPressedMouseMove: true }
        });

        const candlestickSeries = chart.addCandlestickSeries({
            upColor: '#089981', downColor: '#f23645',
            borderVisible: false,
            wickUpColor: '#089981', wickDownColor: '#f23645'
        });

        // Fetch data
        fetch('/api/history')
            .then(r => r.json())
            .then(data => {
                candlestickSeries.setData(data.candles);

                document.getElementById('info').innerHTML = 
                    `<strong>XAUUSD M1</strong><br>` +
                    `Candles: ${data.candles.length}<br>` +
                    `<span style="color:#089981">■</span> Support: ${data.sr_info.support}<br>` +
                    `<span style="color:#f23645">■</span> Resistance: ${data.sr_info.resistance}<br>` +
                    `<span style="color:#fff">▲</span> Breakouts: ${data.sr_info.breakouts}`;

                // Draw S/R levels
                fetch('/api/sr-levels')
                    .then(r => r.json())
                    .then(sr => {
                        // Draw Support lines
                        sr.support.forEach(level => {
                            const isActive = !level.broken;

                            // Main support line
                            const lineSeries = chart.addLineSeries({
                                color: '#089981',
                                lineWidth: 2,
                                priceLineVisible: false,
                                lastValueVisible: isActive,  // Only show active levels
                                crosshairMarkerVisible: false,
                                title: 'S'
                            });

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

                            // Draw trigger line (dotted line below support)
                            if (isActive) {
                                const triggerLine = chart.addLineSeries({
                                    color: '#089981',
                                    lineWidth: 1,
                                    lineStyle: 2,  // Dotted
                                    priceLineVisible: false,
                                    lastValueVisible: true,
                                    crosshairMarkerVisible: false,
                                    title: 'Trigger'
                                });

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

                        // Draw Resistance lines
                        sr.resistance.forEach(level => {
                            const isActive = !level.broken;

                            // Main resistance line
                            const lineSeries = chart.addLineSeries({
                                color: '#f23645',
                                lineWidth: 2,
                                priceLineVisible: false,
                                lastValueVisible: isActive,  // Only show active levels
                                crosshairMarkerVisible: false,
                                title: 'R'
                            });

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

                            // Draw trigger line (dotted line above resistance)
                            if (isActive) {
                                const triggerLine = chart.addLineSeries({
                                    color: '#f23645',
                                    lineWidth: 1,
                                    lineStyle: 2,  // Dotted
                                    priceLineVisible: false,
                                    lastValueVisible: true,
                                    crosshairMarkerVisible: false,
                                    title: 'Trigger'
                                });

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

                        // Mark breakouts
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

        window.addEventListener('resize', () => {
            chart.resize(window.innerWidth, window.innerHeight);
        });
    </script>
</body>
</html>
    """

#------------------------------------------------------------------------------
# API Endpoints
#------------------------------------------------------------------------------

@app.route('/api/history')
def history():
    """Return candle data"""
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
    """Return Support & Resistance levels"""
    return jsonify({
        'support': sr_data['support'],
        'resistance': sr_data['resistance'],
        'breakouts': sr_data['breakouts']
    })

#------------------------------------------------------------------------------
# Run Server
#------------------------------------------------------------------------------

if __name__ == '__main__':
    print("\n" + "="*50)
    print("🚀 Server starting...")
    print("="*50)
    print(f"📊 Chart: http://localhost:5000")
    print(f"🔗 API: http://localhost:5000/api/sr-levels")
    print("="*50 + "\n")
    app.run(debug=True, port=5000)