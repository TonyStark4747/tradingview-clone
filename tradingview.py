import pandas as pd
from datetime import datetime

# Load your CSV
df = pd.read_csv('GOLD_M1.csv', 
                 sep='\t',  # Tab-separated
                 skiprows=0)  # First row is header

# Rename columns to standard format
df.columns = ['date', 'time', 'open', 'high', 'low', 'close', 'tickvol', 'vol', 'spread']

# Combine date + time into single datetime column
df['datetime'] = pd.to_datetime(df['date'] + ' ' + df['time'], format='%Y.%m.%d %H:%M:%S')

# Convert to Unix timestamp (required by TradingView)
df['timestamp'] = (df['datetime'].astype('int64') // 10**9).astype(int)

# Keep only necessary columns for charting
df_chart = df[['timestamp', 'open', 'high', 'low', 'close', 'tickvol']].copy()
df_chart.rename(columns={'tickvol': 'volume'}, inplace=True)

# Sort by timestamp (ascending)
df_chart = df_chart.sort_values('timestamp').reset_index(drop=True)

# Verify data
print("✓ Data loaded successfully!")
print(f"  Total candles: {len(df_chart)}")
print(f"  Date range: {df['datetime'].min()} to {df['datetime'].max()}")
print(f"  First candle: {df_chart.iloc[0].to_dict()}")
print(f"  Last candle: {df_chart.iloc[-1].to_dict()}")

# Save prepared data for server
df_chart.to_csv('gold_m1_prepared.csv', index=False)
print("\n✓ Prepared data saved to 'gold_m1_prepared.csv'")
