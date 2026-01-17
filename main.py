import os
import requests
from datetime import datetime
import pytz 
import ccxt

# --- ⚙️ CONFIGURATION ---
# We fetch the webhook from GitHub Secrets for security
DISCORD_WEBHOOK = os.environ.get("DISCORD_WEBHOOK")

# Timezone Setting (New York)
MY_TIMEZONE = pytz.timezone('America/New_York')

# Pairs to monitor
PAIRS = [
    'BTC/USDT', 'ETH/USDT', 'SOL/USDT', 'BNB/USDT', 'XRP/USDT',
    'ADA/USDT', 'AVAX/USDT', 'TRX/USDT', 'DOT/USDT', 'MATIC/USDT',
    'LINK/USDT', 'LTC/USDT', 'BCH/USDT', 'ATOM/USDT', 'NEAR/USDT',
    'SUI/USDT', 'APT/USDT', 'ARB/USDT', 'OP/USDT', 'TIA/USDT',
    'DOGE/USDT', 'SHIB/USDT', 'PEPE/USDT', 'WIF/USDT', 'BONK/USDT',
    'RNDR/USDT', 'FET/USDT', 'WLD/USDT'
]

exchange = ccxt.binance()

# --- 🧠 LOGIC ENGINE ---
def get_current_ny_time():
    return datetime.now(MY_TIMEZONE)

def get_candle_data(symbol, tf):
    try:
        ohlcv = exchange.fetch_ohlcv(symbol, timeframe=tf, limit=3)
        if not ohlcv or len(ohlcv) < 3: return ("Neutral", "-")
        
        c1, c2 = ohlcv[-2], ohlcv[-3] 
        h1, l1, cl1 = c1[2], c1[3], c1[4]
        h2, l2, cl2 = c2[2], c2[3], c2[4]

        # Structure
        is_bull_struct = cl1 > cl2
        is_bear_struct = cl1 < cl2
        
        # Sweep
        did_sweep_low = (l1 < l2) and (cl1 > l2)
        did_sweep_high = (h1 > h2) and (cl1 < h2)

        # Strength
        quality = "Free" 
        range_len = h1 - l1
        if range_len > 0:
            close_pos = (cl1 - l1) / range_len
            if did_sweep_low and close_pos > 0.4: quality = "Strict"
            if did_sweep_high and close_pos < 0.6: quality = "Strict"

        if did_sweep_low:  return ("Bull Sweep", quality)
        if did_sweep_high: return ("Bear Sweep", quality)
        if is_bull_struct: return ("Bullish", "Trend")
        if is_bear_struct: return ("Bearish", "Trend")
        return ("Neutral", "-")
    except: return ("Error", "-")

def check_validity(data_tuple, direction):
    status = data_tuple[0] 
    if direction == "LONG": return status in ["Bullish", "Bull Sweep"]
    elif direction == "SHORT": return status in ["Bearish", "Bear Sweep"]
    return False

def send_discord_table(setups):
    if not setups:
        print("   No setups found this cycle.")
        return

    tf_order = {"H1": 1, "M30": 2, "M15": 3}
    setups.sort(key=lambda x: tf_order.get(x['tf'], 4)) 

    table_lines = []
    table_lines.append(f"{'SYMBOL':<9} | {'TF':<3} | {'SIDE':<5} | {'TYPE':<6} | {'CONTEXT'}")
    table_lines.append("-" * 50)

    for s in setups:
        line = f"{s['symbol']:<9} | {s['tf']:<3} | {s['side']:<5} | {s['type']:<6} | {s['context']}"
        table_lines.append(line)
    
    table_str = "\n".join(table_lines)
    embed_desc = f"```text\n{table_str}\n```"
    ny_time_str = get_current_ny_time().strftime('%H:%M')
    
    payload = {
        "embeds": [{
            "title": f"🔥 Market Scan Results - {ny_time_str} NY",
            "description": embed_desc,
            "color": 3447003
        }]
    }

    if DISCORD_WEBHOOK:
        try:
            requests.post(DISCORD_WEBHOOK, json=payload)
        except Exception as e:
            print(f"Discord Error: {e}")
    else:
        print("❌ Error: Webhook URL not found in secrets.")

def scan_market():
    ny_now = get_current_ny_time()
    current_min = ny_now.minute
    now_str = ny_now.strftime('%H:%M:%S')

    # Gates (Slightly wider buffer for GitHub Action latency)
    run_h1 = (current_min < 10) or (current_min > 50)
    run_m30 = run_h1 or (20 < current_min < 40)

    print(f"\n--- ⏳ Scanning Market ({now_str} NY) ---")
    print(f"    [Modes] M15: ACTIVE | M30: {'ACTIVE' if run_m30 else '-'} | H1: {'ACTIVE' if run_h1 else '-'}")

    found_setups = []

    for symbol in PAIRS:
        d_d1 = get_candle_data(symbol, '1d')
        d_h4 = get_candle_data(symbol, '4h')
        d_m15 = get_candle_data(symbol, '15m')
        d_m30 = get_candle_data(symbol, '30m') if run_m30 else ("Skipped", "-")
        d_h1 = get_candle_data(symbol, '1h') if run_h1 else ("Skipped", "-")
        clean_sym = symbol.replace("/USDT", "")

        # LONG
        if check_validity(d_d1, "LONG") and check_validity(d_h4, "LONG"):
            if d_m15[0] == "Bull Sweep":
                found_setups.append({"symbol": clean_sym, "tf": "M15", "side": "LONG", "type": d_m15[1], "context": "D1+H4 Bull"})
            if run_m30 and d_m30[0] == "Bull Sweep":
                found_setups.append({"symbol": clean_sym, "tf": "M30", "side": "LONG", "type": d_m30[1], "context": "D1+H4 Bull"})
            if run_h1 and d_h1[0] == "Bull Sweep":
                 found_setups.append({"symbol": clean_sym, "tf": "H1", "side": "LONG", "type": d_h1[1], "context": "D1+H4 Bull"})

        # SHORT
        if check_validity(d_d1, "SHORT") and check_validity(d_h4, "SHORT"):
            if d_m15[0] == "Bear Sweep":
                found_setups.append({"symbol": clean_sym, "tf": "M15", "side": "SHORT", "type": d_m15[1], "context": "D1+H4 Bear"})
            if run_m30 and d_m30[0] == "Bear Sweep":
                found_setups.append({"symbol": clean_sym, "tf": "M30", "side": "SHORT", "type": d_m30[1], "context": "D1+H4 Bear"})
            if run_h1 and d_h1[0] == "Bear Sweep":
                found_setups.append({"symbol": clean_sym, "tf": "H1", "side": "SHORT", "type": d_h1[1], "context": "D1+H4 Bear"})

        # Special H1 Logic
        if run_h1:
            already_added = any(x['symbol'] == clean_sym and x['tf'] == 'H1' for x in found_setups)
            if not already_added:
                if check_validity(d_d1, "LONG") and d_h1[0] == "Bull Sweep":
                    found_setups.append({"symbol": clean_sym, "tf": "H1", "side": "LONG", "type": d_h1[1], "context": "D1 Bull"})
                elif check_validity(d_d1, "SHORT") and d_h1[0] == "Bear Sweep":
                    found_setups.append({"symbol": clean_sym, "tf": "H1", "side": "SHORT", "type": d_h1[1], "context": "D1 Bear"})

    send_discord_table(found_setups)

# --- EXECUTE ONCE ---
if __name__ == "__main__":
    scan_market()