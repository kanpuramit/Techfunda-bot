import os
import io
import requests
import yfinance as yf
import pandas as pd

BOT_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"].strip()
CHAT_ID = os.environ["TELEGRAM_CHAT_ID"].strip()

# Weekly Breakout & TechnoFunda Filters
NEAR_52W_PCT = 10.0         # 52-Week High ke 10% ke andar
MIN_WEEKLY_VOL_RATIO = 1.2  # Current week vol >= 1.2x of 10-week avg
MIN_RS_DIFF = 5.0           # Nifty 50 se kam se kam 5% zyada 26-week return
MIN_REV_GROWTH = 10.0       # YoY Revenue Growth >= 10%
MIN_EARN_GROWTH = 10.0      # YoY Earnings Growth >= 10%

def send_telegram(message):
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    payload = {"chat_id": CHAT_ID, "text": message, "parse_mode": "HTML"}
    r = requests.post(url, json=payload, timeout=15)
    print("Telegram Status:", r.status_code, r.text)

def get_all_nse_symbols():
    """NSE ke saare listed equity shares ki official CSV se symbols laata hai."""
    url = "https://nsearchives.nseindia.com/content/equities/EQUITY_L.csv"
    headers = {"User-Agent": "Mozilla/5.0"}
    try:
        r = requests.get(url, headers=headers, timeout=20)
        r.raise_for_status()
        df = pd.read_csv(io.StringIO(r.text))
        symbols = [s.strip() for s in df["SYMBOL"].dropna().tolist()]
        print(f"Total NSE symbols fetched: {len(symbols)}")
        return symbols
    except Exception as e:
        print(f"Failed to fetch NSE list: {e}")
        return []

def get_nifty_26w_return():
    nifty = yf.Ticker("^NSEI").history(period="1y", interval="1wk")
    if len(nifty) >= 27:
        return ((nifty["Close"].iloc[-1] - nifty["Close"].iloc[-27]) / nifty["Close"].iloc[-27]) * 100
    return 0.0

def run_scan():
    symbols = get_all_nse_symbols()
    if not symbols:
        send_telegram("⚠️ NSE stock list fetch nahi ho payi.")
        return

    nifty_ret = get_nifty_26w_return()
    tech_hits = []
    batch_size = 100

    # Step 1: Fast Technical Scan (Batches of 100)
    for i in range(0, len(symbols), batch_size):
        batch = [f"{s}.NS" for s in symbols[i:i + batch_size]]
        try:
            data = yf.download(
                batch,
                period="2y",
                interval="1wk",
                group_by="ticker",
                threads=True,
                progress=False
            )
        except Exception as e:
            print(f"Batch error {i}: {e}")
            continue

        for sym_ns in batch:
            sym = sym_ns.replace(".NS", "")
            try:
                hist = data[sym_ns].dropna() if len(batch) > 1 else data.dropna()
                if len(hist) < 55:
                    continue

                cmp = round(float(hist["Close"].iloc[-1]), 2)
                prev_52w_high = round(float(hist["High"].iloc[-53:-1].max()), 2)
                curr_52w_high = round(float(hist["High"].iloc[-52:].max()), 2)
                if curr_52w_high <= 0:
                    continue

                pct_below_52w = round(((curr_52w_high - cmp) / curr_52w_high) * 100, 2)
                is_breakout = (pct_below_52w <= NEAR_52W_PCT) or (cmp > prev_52w_high)
                if not is_breakout:
                    continue

                curr_wk_vol = float(hist["Volume"].iloc[-1])
                avg_10w_vol = float(hist["Volume"].iloc[-11:-1].mean())
                vol_ratio = round(curr_wk_vol / avg_10w_vol, 2) if avg_10w_vol > 0 else 0
                if vol_ratio < MIN_WEEKLY_VOL_RATIO:
                    continue

                close_26w = float(hist["Close"].iloc[-27])
                if close_26w <= 0:
                    continue
                stock_26w_ret = ((cmp - close_26w) / close_26w) * 100
                rs_score = round(stock_26w_ret - nifty_ret, 2)
                if rs_score < MIN_RS_DIFF:
                    continue

                tag = "🔥 FRESH 52W BO" if cmp > prev_52w_high else f"Near 52W (-{pct_below_52w}%)"
                tech_hits.append((sym, cmp, tag, vol_ratio, rs_score))
            except Exception:
                continue

    print(f"Technical hits before fundamental filter: {len(tech_hits)}")

    # Step 2: Fundamental Filter (Sirf technical pass stocks par)
    final_hits = []
    for sym, cmp, tag, vol_ratio, rs_score in tech_hits:
        try:
            info = yf.Ticker(f"{sym}.NS").info
            rev_g = round((info.get("revenueGrowth") or 0) * 100, 2)
            earn_g = round((info.get("earningsGrowth") or 0) * 100, 2)

            if rev_g >= MIN_REV_GROWTH and earn_g >= MIN_EARN_GROWTH:
                final_hits.append(
                    f"• <b>{sym}</b> | ₹{cmp}\n"
                    f"  <i>{tag}</i> | Vol: <b>{vol_ratio}x</b>\n"
                    f"  RS: +{rs_score}% | Rev: +{rev_g}% | PAT: +{earn_g}%"
                )
        except Exception:
            continue

    # Telegram Message (4096 char limit safe)
    if final_hits:
        header = f"<b>📊 All-NSE TechnoFunda Breakout ({len(final_hits)} stocks)</b>\n\n"
        msg = header
        for line in final_hits:
            if len(msg) + len(line) > 3900:
                send_telegram(msg)
                msg = ""
            msg += line + "\n\n"
        if msg.strip():
            send_telegram(msg)
    else:
        send_telegram(
            f"ℹ️ <b>All-NSE Scan Complete</b>\n"
            f"Total Scanned: {len(symbols)} stocks\n"
            f"Technical Pass: {len(tech_hits)} stocks\n"
            f"Fundamental + Technical Match: 0 stocks"
        )

if __name__ == "__main__":
    run_scan()
