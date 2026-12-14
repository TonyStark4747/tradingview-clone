# Breakout/Breakdown Price Adjuster for Prop Firm Trading

def calculate_adjusted_price():
    print("=" * 50)
    print("    BREAKOUT/BREAKDOWN PRICE ADJUSTER")
    print("=" * 50)
    print()
    
    # Input 1: O for breakout, D for breakdown
    trade_type = input("Enter O for Breakout or D for Breakdown: ").strip().upper()
    
    # Input 2: Break price (from indicator)
    break_price = float(input("Enter break price from indicator: "))
    
    # Input 3: TradingView current price
    tv_price = float(input("Enter TradingView current price: "))
    
    # Input 4: Prop firm (TradeLocker) current price
    prop_price = float(input("Enter prop firm current price: "))
    
    print()
    print("=" * 50)
    print("    CALCULATION STEPS")
    print("=" * 50)
    
    # Step 1: Calculate difference between break price and TV price (always positive)
    difference = abs(break_price - tv_price)
    print(f"\nStep 1: Calculate Difference (Always Positive)")
    print(f"  |Break Price - TV Price| = Difference")
    print(f"  |{break_price} - {tv_price}| = {difference}")
    
    # Step 2: Adjust prop price based on trade type
    print(f"\nStep 2: Adjust Prop Firm Price")
    
    if trade_type == 'O':  # Breakout
        adjusted_price = prop_price + difference
        print(f"  Trade Type: BREAKOUT")
        print(f"  Prop Price + Difference = Adjusted Price")
        print(f"  {prop_price} + {difference} = {adjusted_price}")
    elif trade_type == 'D':  # Breakdown
        adjusted_price = prop_price - difference
        print(f"  Trade Type: BREAKDOWN")
        print(f"  Prop Price - Difference = Adjusted Price")
        print(f"  {prop_price} - {difference} = {adjusted_price}")
    else:
        print("\n❌ ERROR: Invalid input! Use 'O' for Breakout or 'D' for Breakdown")
        return
    
    print()
    print("=" * 50)
    print("    RESULT")
    print("=" * 50)
    print(f"\n✅ Adjusted Price for Prop Firm: {adjusted_price}")
    print(f"\n   Trade at: {adjusted_price}")
    print()
    print("=" * 50)
    
    return adjusted_price

# Run the script
if __name__ == "__main__":
    calculate_adjusted_price()
