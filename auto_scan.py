import io
import json
import os
from datetime import datetime, timezone, timedelta

import numpy as np
import pandas as pd
import requests
import yfinance as yf

IST = timezone(timedelta(hours=5, minutes=30))
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "").strip()


def get_all_nse_symbols():
    url = "https://nsearchives.nseindia.com/content/equities/EQUITY_L.csv"
    r = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=20)
    r.raise_for_status()
    df = pd.read_csv(io.StringIO(r.text))
    return [s.strip() for s in df["SYMBOL"].dropna()]


def rsi(s, n=14):
    d = s.diff()
    g = d.clip(lower=0).ewm(alpha=1 / n, min_periods=n, adjust=False).mean()
    l = (-d.clip(upper=0)).ewm(alpha=1 / n, min_periods=n, adjust=False).mean()
    return 100 - 100 / (1 + g / l)


def pct(new, old):
    return (new - old) / old * 100 if old > 0 else 0.0


def analyse(sym, hist, benchmark_close=None):
    c, h, l, o, v = (hist[k] for k in ["Close", "High", "Low", "Open", "Volume"])
    cmp, prev = float(c.iloc[-1]), float(c.iloc[-2])
    high_52w = float(h.iloc[-252:].max())
    below = (high_52w - cmp) / high_52w * 100

    ema10 = c.ewm(span=10, adjust=False).mean()
    ema20 = c.ewm(span=20, adjust=False).mean()
    ema21 = float(c.ewm(span=21, adjust=False).mean().iloc[-1])
    ma50 = float(c.rolling(50).mean().iloc[-1])
    ma200_series = c.rolling(200).mean()
    ma200 = float(ma200_series.iloc[-1])

    vol = float(v.iloc[-1])
    avg_vol = float(v.iloc[-21:-1].mean())
    last_10 = c.diff().iloc[-11:-1]
    down_vol = v.iloc[-11:-1][last_10 < 0]
    max_down = float(down_vol.max()) if not down_vol.empty else 0.0

    def raw_rs(end):
        base = float(c.iloc[end])
        return 0.6 * pct(base, float(c.iloc[end - 63])) + 0.4 * pct(base, float(c.iloc[end - 126]))

    tr = pd.concat([h - l, (h - c.shift()).abs(), (l - c.shift()).abs()], axis=1).max(axis=1)
    d_rsi = rsi(c)
    w_rsi = rsi(c.resample("W-FRI").last().dropna())
    fractals = h[h == h.rolling(5, center=True).max()]

    # Benchmark-relative strength line (Nifty 50). Kept separate from the
    # existing universe-ranked RS (100) score.
    rs_line = pd.Series(dtype=float)
    rs_line_new_high = False
    rs_vs_nifty_3m = 0.0
    if benchmark_close is not None and not benchmark_close.empty:
        aligned = pd.concat([c.rename("stock"), benchmark_close.rename("nifty")], axis=1).dropna()
        if len(aligned) >= 130 and float(aligned["nifty"].iloc[-1]) > 0:
            rs_line = aligned["stock"] / aligned["nifty"]
            rs_line_new_high = bool(rs_line.iloc[-1] >= rs_line.iloc[-64:-1].max())
            stock_3m = pct(float(aligned["stock"].iloc[-1]), float(aligned["stock"].iloc[-64]))
            nifty_3m = pct(float(aligned["nifty"].iloc[-1]), float(aligned["nifty"].iloc[-64]))
            rs_vs_nifty_3m = stock_3m - nifty_3m

    # Practical VCP proxy: three successively contracting 10-session ranges,
    # a tight recent range and lower recent volume. It is a screening heuristic,
    # not a visual/hand-drawn VCP confirmation.
    def segment_range(start, end):
        seg = h.iloc[start:end]
        if len(seg) < 8 or float(seg.min()) <= 0:
            return np.nan
        return (float(seg.max()) / float(seg.min()) - 1) * 100

    ranges = [segment_range(-40, -30), segment_range(-30, -20), segment_range(-20, -10)]
    contractions = all(pd.notna(x) for x in ranges) and ranges[0] > ranges[1] > ranges[2]
    recent_tightness = segment_range(-10, None)
    vol_5 = float(v.iloc[-5:].mean())
    vol_20 = float(v.iloc[-20:].mean())
    volume_dryup = bool(vol_20 > 0 and vol_5 / vol_20 <= 0.75)
    is_vcp = bool(contractions and pd.notna(recent_tightness) and recent_tightness <= 8
                  and volume_dryup and below <= 25)

    def crossed(level):
        return bool(cmp > level and prev <= level)

    return {
        "Symbol": sym,
        **{f"dma{n}": bool(cmp > c.iloc[-n:].mean()) for n in (20, 50, 100, 200)},
        "advance": bool(cmp > prev),
        "decline": bool(cmp < prev),
        "new_high": bool(h.iloc[-1] >= high_52w),
        "new_low": bool(l.iloc[-1] <= l.iloc[-252:].min()),
        "Price (₹)": round(cmp, 2),
        "1D (%)": round(pct(cmp, prev), 2),
        "pct_below_52w": round(below, 2),
        "is_fresh_bo": bool(cmp > h.iloc[-253:-1].max()),
        "Daily Vol": round(vol / avg_vol, 2) if avg_vol > 0 else 0.0,
        "Turnover (Cr)": round(float((c * v).iloc[-20:].mean()) / 1e7, 2),
        "1M (%)": round(pct(cmp, float(c.iloc[-22])), 2),
        "From 50MA (%)": round(pct(cmp, ma50), 2),
        "ATR (%)": round(float(tr.rolling(14).mean().iloc[-1]) / cmp * 100, 2),
        "Raw_RS": raw_rs(-1),
        "Raw_RS_Old": raw_rs(-22),
        "RS Line New High": rs_line_new_high,
        "RS vs Nifty 3M (%)": round(rs_vs_nifty_3m, 2),
        "VCP": is_vcp,
        "VCP Tightness (%)": round(float(recent_tightness), 2) if pd.notna(recent_tightness) else None,
        "Volume Dry-up": volume_dryup,
        "MA (21/50/200)": " ".join("✅" if cmp > m else "❌" for m in (ema21, ma50, ma200)),
        "above_21": bool(cmp > ema21),
        "is_stage2": bool(cmp > ma50 > ma200 and ma200 >= ma200_series.iloc[-21] and below <= 25),
        "is_pocket_pivot": bool(cmp > prev and max_down > 0 and vol > max_down),
        "EMA21": round(ema21, 2),
        "MA50": round(ma50, 2),
        "MA200": round(ma200, 2),
        "d_rsi": round(float(d_rsi.iloc[-1]), 1),
        "w_rsi": round(float(w_rsi.iloc[-1]), 1),
        "d_rsi_above_ma": bool(d_rsi.iloc[-1] > d_rsi.rolling(14).mean().iloc[-1]),
        "Gap (%)": round(pct(float(o.iloc[-1]), prev), 2),
        "is_ema_cross_10_20": bool(ema10.iloc[-1] > ema20.iloc[-1] and ema10.iloc[-2] <= ema20.iloc[-2]),
        "is_darvas_bo": crossed(h.iloc[-21:-1].max()),  # simple 20-day box
        "is_fractal_bo": bool(len(fractals)) and crossed(fractals.iloc[-1]),
        "is_dpivot_cross": crossed((h.iloc[-2] + l.iloc[-2] + prev) / 3),
    }


def send_telegram_alert(df_top, total_scanned, scan_time):
    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_ID:
        print("Telegram secrets missing, skipping alert.")
        return
    lines = [f"🚀 *Daily NSE Technical Scan ({scan_time})*",
             f"Scanned: `{total_scanned}` stocks | Passed: `{len(df_top)}`\n"]
    bo_df = df_top[df_top["is_fresh_bo"]].head(15)
    if bo_df.empty:
        lines.append("Aaj koi fresh 52W breakout match nahi hua.")
    else:
        lines.append("🔥 *Top 52W Breakouts:*")
        for _, r in bo_df.iterrows():
            lines.append(f"• *{r['Symbol']}* — ₹{r['Price (₹)']} ({r['1D (%)']:+}%) | "
                         f"RS: `{r['RS (100)']}` | Vol: `{r['Daily Vol']}x` | "
                         f"Quality: `{r.get('Breakout Quality', 0)}`")
    try:
        resp = requests.post(
            f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage",
            json={"chat_id": TELEGRAM_CHAT_ID, "text": "\n".join(lines), "parse_mode": "Markdown"},
            timeout=20)
        print("Telegram Status:", resp.status_code)
    except Exception as e:
        print("Telegram Error:", type(e).__name__)


def main():
    symbols = get_all_nse_symbols()
    rows, errors = [], 0
    try:
        benchmark = yf.Ticker("^NSEI").history(period="2y", interval="1d")["Close"].dropna()
        # history() dates have a timezone, download() dates do not
        benchmark.index = benchmark.index.tz_localize(None).normalize()
    except Exception as e:
        print("Nifty benchmark unavailable; RS Line fields will use neutral defaults:", type(e).__name__)
        benchmark = pd.Series(dtype=float)
    for i in range(0, len(symbols), 50):
        batch = [f"{s}.NS" for s in symbols[i:i + 50]]
        try:
            data = yf.download(batch, period="2y", interval="1d", group_by="ticker",
                               threads=True, progress=False)
        except Exception as e:
            print(f"Batch {i} failed: {e}")
            continue
        for ticker in batch:
            try:
                hist = data[ticker] if isinstance(data.columns, pd.MultiIndex) else data
                hist = hist.dropna()
                if len(hist) >= 220:
                    rows.append(analyse(ticker[:-3], hist, benchmark))
            except Exception as e:
                errors += 1
                print(f"{ticker}: {e}")

    if not rows:
        raise SystemExit("No valid data found.")

    df = pd.DataFrame(rows)
    for new, raw in (("RS (100)", "Raw_RS"), ("RS_Old", "Raw_RS_Old")):
        df[new] = (df[raw].rank(pct=True) * 100).round().astype(int).clip(1, 100)
    df["RS Δ"] = df["RS (100)"] - df["RS_Old"]
    # Explainable 0-100 technical quality score; not a probability of success.
    df["Breakout Quality"] = (
        (df["RS (100)"] >= 80).astype(int) * 20
        + (df["is_stage2"]).astype(int) * 15
        + (df["Daily Vol"] >= 1.5).astype(int) * 15
        + (df["pct_below_52w"] <= 10).astype(int) * 10
        + (df["VCP"]).astype(int) * 15
        + (df["RS Line New High"]).astype(int) * 15
        + (df["above_21"]).astype(int) * 10
    ).clip(0, 100)
    flags = ["dma20", "dma50", "dma100", "dma200", "advance", "decline", "new_high", "new_low"]
    breadth = {"total": len(df), **{k: int(df[k].sum()) for k in flags}}
    save = df[df["pct_below_52w"] <= 35].drop(columns=["Raw_RS", "Raw_RS_Old", "RS_Old", *flags])
    save = save.sort_values(["RS (100)", "Daily Vol"], ascending=False).reset_index(drop=True)

    scan_time = datetime.now(IST).strftime("%d %b %Y, %I:%M %p IST")
    payload = {"updated_at": scan_time, "total_scanned": len(df), "breadth": breadth,
               "stocks": json.loads(save.to_json(orient="records"))}
    with open("latest_scan.json", "w", encoding="utf-8") as f:
        json.dump(payload, f)
    print(f"Scanned {len(df)}, saved {len(save)}, errors {errors}")

    top = save[(save["RS (100)"] >= 65) & (save["Daily Vol"] >= 1) & (save["Turnover (Cr)"] >= 5)]
    send_telegram_alert(top, len(df), scan_time)


if __name__ == "__main__":
    main()
    
