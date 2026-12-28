import io
import json
import os
from datetime import datetime, timezone, timedelta
import requests
import yfinance as yf
import pandas as pd

IST = timezone(timedelta(hours=5, minutes=30))
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "").strip()

def get_all_nse_symbols():
    url = "https://nsearchives.nseindia.com/content/equities/EQUITY_L.csv"
    headers = {"User-Agent": "Mozilla/5.0"}
    r = requests.get(url, headers=headers, timeout=20)
    r.raise_for_status()
    df = pd.read_csv(io.StringIO(r.text))
    return [s.strip() for s in df["SYMBOL"].dropna().tolist()]

def send_telegram_alert(df_top, total_scanned, scan_time):
    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_ID:
        print("Telegram secrets missing, skipping alert.")
        return

    bo_df = df_top[df_top["is_fresh_bo"]].head(15)
    lines = [f"🚀 *Daily NSE Technical Scan ({scan_time})*", f"Scanned: `{total_scanned}` stocks | Passed: `{len(df_top)}`\n"]
    if not bo_df.empty:
        lines.append("🔥 *Top 52W Breakouts:*")
        for _, r in bo_df.iterrows():
            lines.append(f"• *{r['Symbol']}* — ₹{r['Price (₹)']} ({r['1D (%)']:+}%) | RS: `{r['RS (100)']}` | Vol: `{r['Daily Vol']}x`")
    else:
        lines.append("Aaj koi fresh 52W breakout match nahi hua.")

    msg = "\n".join(lines)
    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
    try:
        resp = requests.post(url, json={"chat_id": TELEGRAM_CHAT_ID, "text": msg, "parse_mode": "Markdown"}, timeout=20)
        print("Telegram Status:", resp.status_code)
    except Exception as e:
        print("Telegram Error:", e)

def main():
    symbols = get_all_nse_symbols()
    all_candidates = []
    batch_size = 50

    for i in range(0, len(symbols), batch_size):
        batch = [f"{s}.NS" for s in symbols[i:i + batch_size]]
        try:
            data = yf.download(batch, period="2y", interval="1d", group_by="ticker", threads=True, progress=False)
        except Exception:
            continue

        for sym_ns in batch:
            sym = sym_ns.replace(".NS", "")
            try:
                hist = data[sym_ns].dropna() if len(batch) > 1 else data.dropna()
                if len(hist) < 220:
                    continue

                close = hist["Close"]
                high = hist["High"]
                low = hist["Low"]
                vol = hist["Volume"]
                cmp = round(float(close.iloc[-1]), 2)
                prev_c = float(close.iloc[-2])
                chg_1d = round(((cmp - prev_c) / prev_c) * 100, 2) if prev_c > 0 else 0.0

                prev_52w_high = float(high.iloc[-253:-1].max())
                curr_52w_high = float(high.iloc[-252:].max())
                if curr_52w_high <= 0:
                    continue
                pct_below_52w = round(((curr_52w_high - cmp) / curr_52w_high) * 100, 2)
                is_fresh_bo = bool(cmp > prev_52w_high)

                ema21 = float(close.ewm(span=21, adjust=False).mean().iloc[-1])
                ma50 = float(close.rolling(50).mean().iloc[-1])
                ma200 = float(close.rolling(200).mean().iloc[-1])
                ma200_prev = float(close.rolling(200).mean().iloc[-21])

                above_21 = bool(cmp > ema21)
                above_50 = bool(cmp > ma50)
                above_200 = bool(cmp > ma200)
                ma_check = f"{'✅' if above_21 else '❌'} {'✅' if above_50 else '❌'} {'✅' if above_200 else '❌'}"
                dist_50ma = round(((cmp - ma50) / ma50) * 100, 2) if ma50 > 0 else 0.0

                is_stage2 = bool((cmp > ma50 > ma200) and (ma200 >= ma200_prev) and (pct_below_52w <= 25.0))

                curr_vol = float(vol.iloc[-1])
                avg_20d_vol = float(vol.iloc[-21:-1].mean())
                daily_vol_ratio = round(curr_vol / avg_20d_vol, 2) if avg_20d_vol > 0 else 0.0

                last_10 = hist.iloc[-11:-1]
                down_vols = last_10[last_10["Close"] < last_10["Close"].shift(1)]["Volume"]
                max_down_vol = float(down_vols.max()) if not down_vols.empty else 0.0
                is_pocket_pivot = bool((cmp > prev_c) and (curr_vol > max_down_vol) and (max_down_vol > 0))

                c_1m = float(close.iloc[-22]) if len(close) >= 22 else float(close.iloc[0])
                ret_1m = round(((cmp - c_1m) / c_1m) * 100, 2) if c_1m > 0 else 0.0
                c_3m = float(close.iloc[-64]) if len(close) >= 64 else float(close.iloc[0])
                c_6m = float(close.iloc[-127]) if len(close) >= 127 else float(close.iloc[0])
                ret_3m = ((cmp - c_3m) / c_3m) * 100 if c_3m > 0 else 0
                ret_6m = ((cmp - c_6m) / c_6m) * 100 if c_6m > 0 else 0
                raw_rs = (0.6 * ret_3m) + (0.4 * ret_6m)

                c_4m = float(close.iloc[-85]) if len(close) >= 85 else float(close.iloc[0])
                c_7m = float(close.iloc[-148]) if len(close) >= 148 else float(close.iloc[0])
                ret_3m_old = ((c_1m - c_4m) / c_4m) * 100 if c_4m > 0 else 0
                ret_6m_old = ((c_1m - c_7m) / c_7m) * 100 if c_7m > 0 else 0
                raw_rs_old = (0.6 * ret_3m_old) + (0.4 * ret_6m_old)

                prev_close = close.shift(1)
                tr = pd.concat([high - low, (high - prev_close).abs(), (low - prev_close).abs()], axis=1).max(axis=1)
                atr_pct = round((float(tr.rolling(14).mean().iloc[-1]) / cmp) * 100, 2)

                all_candidates.append({
                    "Symbol": sym,
                    "Price (₹)": cmp,
                    "1D (%)": chg_1d,
                    "pct_below_52w": pct_below_52w,
                    "is_fresh_bo": is_fresh_bo,
                    "Daily Vol": daily_vol_ratio,
                    "1M (%)": ret_1m,
                    "From 50MA (%)": dist_50ma,
                    "ATR (%)": atr_pct,
                    "Raw_RS": raw_rs,
                    "Raw_RS_Old": raw_rs_old,
                    "MA (21/50/200)": ma_check,
                    "above_21": above_21,
                    "is_stage2": is_stage2,
                    "is_pocket_pivot": is_pocket_pivot,
                    "EMA21": round(ema21, 2),
                    "MA50": round(ma50, 2),
                    "MA200": round(ma200, 2),
                })
            except Exception:
                continue

    if not all_candidates:
        print("No valid data found.")
        return

    df_all = pd.DataFrame(all_candidates)
    df_all["RS (100)"] = (df_all["Raw_RS"].rank(pct=True) * 100).round(0).astype(int).clip(1, 100)
    df_all["RS_Old"] = (df_all["Raw_RS_Old"].rank(pct=True) * 100).round(0).astype(int).clip(1, 100)
    df_all["RS Δ"] = df_all["RS (100)"] - df_all["RS_Old"]

    # Keep only relevant universe (within 35% of 52W High) so JSON stays fast & lightweight
    df_save = df_all[df_all["pct_below_52w"] <= 35.0].drop(columns=["Raw_RS", "Raw_RS_Old", "RS_Old"])
    df_save = df_save.sort_values(by=["RS (100)", "Daily Vol"], ascending=[False, False]).reset_index(drop=True)

    scan_time = datetime.now(IST).strftime("%d %b %Y, %I:%M %p IST")
    payload = {
        "updated_at": scan_time,
        "total_scanned": len(symbols),
        "stocks": df_save.to_dict(orient="records")
    }
    with open("latest_scan.json", "w", encoding="utf-8") as f:
        json.dump(payload, f)

    print(f"Saved {len(df_save)} stocks to latest_scan.json")
    send_telegram_alert(df_save[(df_save["RS (100)"] >= 65) & (df_save["Daily Vol"] >= 1.0)], len(symbols), scan_time)

if __name__ == "__main__":
    main()
    
