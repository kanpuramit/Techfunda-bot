import os
import requests
import yfinance as yf
import pandas as pd

# GitHub Secrets se credentials lega
BOT_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"].strip()
CHAT_ID = os.environ["TELEGRAM_CHAT_ID"].strip()

# Apni watchlist yahan add/remove karein (NSE Symbols bina .NS ke)
WATCHLIST = [
    "RELIANCE", "TCS", "SBIN", "BEL", "HAL", "TRENT",
    "SUPRIYA", "SANOFI", "BLISSGVS", "SAKAR", "BEML",
    "EICHERMOT", "LT", "BHARTIARTL", "MCX", "BSE"
]

# Weekly Breakout & TechnoFunda Filters
NEAR_52W_PCT = 10.0        # 52-Week High ke 10% ke andar
MIN_WEEKLY_VOL_RATIO = 1.5 # Current week volume >= 1.5x of 10-week avg volume
MIN_RS_DIFF = 5.0          # Nifty 50 se kam se kam 5% zyada 26-week (6M) return
MIN_REV_GROWTH = 10.0      # YoY Revenue Growth >= 10%
MIN_EARN_GROWTH = 10.0     # YoY Earnings Growth >= 10%

def send_telegram(message):
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    payload = {"chat_id": CHAT_ID, "text": message, "parse_mode": "HTML"}
    r = requests.post(url, json=payload, timeout=15)
    print("Telegram Status:", r.status_code, r.text)

def get_nifty_26w_return():
    nifty = yf.Ticker("^NSEI").history(period="1y", interval="1wk")
    if len(nifty) >= 27:
        return ((nifty["Close"].iloc[-1] - nifty["Close"].iloc[-27]) / nifty["Close"].iloc[-27]) * 100
    return 0.0

def run_scan():
    nifty_ret = get_nifty_26w_return()
    hits = []

    for sym in WATCHLIST:
        try:
            ticker = yf.Ticker(f"{sym}.NS")
            # 2-year Weekly candles fetch karein
            hist = ticker.history(period="2y", interval="1wk")
            if len(hist) < 55:
                continue

            cmp = round(hist["Close"].iloc[-1], 2)

            # Previous 52 weeks ka high (current week ko chhod kar breakout check karne ke liye)
            prev_52w_high = round(hist["High"].iloc[-53:-1].max(), 2)
            curr_52w_high = round(hist["High"].iloc[-52:].max(), 2)
            pct_below_52w = round(((curr_52w_high - cmp) / curr_52w_high) * 100, 2)

            # Weekly Breakout Status
            if cmp > prev_52w_high:
                breakout_tag = "🔥 FRESH 52W BREAKOUT"
            else:
                breakout_tag = f"Within {pct_below_52w}% of 52W High"

            # Weekly Volume Spike (Current Week vs Previous 10-Week Avg)
            curr_wk_vol = hist["Volume"].iloc[-1]
            avg_10w_vol = hist["Volume"].iloc[-11:-1].mean()
            vol_ratio = round(curr_wk_vol / avg_10w_vol, 2) if avg_10w_vol > 0 else 0

            # Relative Strength (26-Week / 6-Month Stock Return vs Nifty 50)
            stock_26w_ret = ((cmp - hist["Close"].iloc[-27]) / hist["Close"].iloc[-27]) * 100
            rs_score = round(stock_26w_ret - nifty_ret, 2)

            # Fundamentals
            info = ticker.info
            rev_g = round((info.get("revenueGrowth") or 0) * 100, 2)
            earn_g = round((info.get("earningsGrowth") or 0) * 100, 2)

            # Apply Weekly TechnoFunda Filters
            is_weekly_breakout = (pct_below_52w <= NEAR_52W_PCT) or (cmp > prev_52w_high)
            is_high_weekly_vol = vol_ratio >= MIN_WEEKLY_VOL_RATIO
            is_high_rs = rs_score >= MIN_RS_DIFF
            is_good_funda = (rev_g >= MIN_REV_GROWTH) and (earn_g >= MIN_EARN_GROWTH)

            if is_weekly_breakout and is_high_weekly_vol and is_high_rs and is_good_funda:
                hits.append(
                    f"• <b>{sym}</b> | ₹{cmp}\n"
                    f"  <i>{breakout_tag}</i>\n"
                    f"  Weekly Vol: <b>{vol_ratio}x</b> (vs 10W Avg)\n"
                    f"  RS vs Nifty (26W): +{rs_score}% | Rev: +{rev_g}% | PAT: +{earn_g}%"
                )
        except Exception as e:
            print(f"Error in {sym}: {e}")
            continue

    if hits:
        msg = "<b>📊 Weekly TechnoFunda Breakout Alert</b>\n\n" + "\n\n".join(hits)
    else:
        msg = (
            f"ℹ️ <b>Weekly TechnoFunda Scan Complete</b>\n"
            f"Watchlist ({len(WATCHLIST)} stocks) mein abhi koi stock "
            f"weekly breakout + {MIN_WEEKLY_VOL_RATIO}x volume + fundamental criteria match nahi hua."
        )

    send_telegram(msg)

if __name__ == "__main__":
    run_scan()
