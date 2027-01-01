import time
import io
import json
import os
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone, timedelta

import numpy as np
import pandas as pd
import requests
import yfinance as yf

IST = timezone(timedelta(hours=5, minutes=30))
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "").strip()


def get_all_nse_symbols():
    """NSE se list laata hai; block (403) ho to pichle scan ki list use karta hai."""
    url = "https://nsearchives.nseindia.com/content/equities/EQUITY_L.csv"
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36",
               "Accept": "text/csv,*/*", "Accept-Language": "en-US,en;q=0.9",
               "Referer": "https://www.nseindia.com/"}
    for attempt in range(3):
        try:
            r = requests.get(url, headers=headers, timeout=20)
            r.raise_for_status()
            df = pd.read_csv(io.StringIO(r.text))
            return [s.strip() for s in df["SYMBOL"].dropna().astype(str)]
        except Exception as e:
            print(f"NSE list nahi mili (try {attempt + 1}): {e}")
            time.sleep(5)
    try:
        with open("latest_scan.json", encoding="utf-8") as f:
            symbols = [x["Symbol"] for x in json.load(f)["stocks"]]
    except (OSError, ValueError, KeyError):
        symbols = []
    if not symbols:
        raise SystemExit("NSE list nahi mili aur purana latest_scan.json bhi nahi hai.")
    print(f"Pichle scan ki list use ho rahi hai: {len(symbols)} stocks")
    return symbols


def rsi(s, n=14):
    d = s.diff()
    g = d.clip(lower=0).ewm(alpha=1 / n, min_periods=n, adjust=False).mean()
    l = (-d.clip(upper=0)).ewm(alpha=1 / n, min_periods=n, adjust=False).mean()
    return 100 - 100 / (1 + g / l)


def pct(new, old):
    return (new - old) / old * 100 if old > 0 else 0.0


def naive(s):
    if s.index.tz is not None:
        s = s.tz_localize(None)
    return s


def nse_csv(url):
    try:
        r = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=20)
        r.raise_for_status()
        df = pd.read_csv(io.StringIO(r.text), skipinitialspace=True)
        df.columns = df.columns.str.strip()
        return df
    except Exception as e:
        print(f"{url}: {e}")
        return pd.DataFrame()


def get_delivery(day):
    df = nse_csv("https://nsearchives.nseindia.com/products/content/"
                 f"sec_bhavdata_full_{day:%d%m%Y}.csv")
    if not {"SYMBOL", "SERIES", "DELIV_PER"} <= set(df.columns):
        return {}
    series = df["SERIES"].astype(str).str.strip()
    per = pd.to_numeric(df["DELIV_PER"], errors="coerce")
    # BE/BZ = Trade-to-Trade: delivery compulsory hai, file me "-" aaye to 100%
    per = per.mask(series.isin(["BE", "BZ"]) & per.isna(), 100.0)
    keep = series.isin(["EQ", "BE", "BZ"]) & per.notna()
    return {str(s).strip(): float(p) for s, p in zip(df.loc[keep, "SYMBOL"], per[keep])}


def get_weekly_delivery(end_day, num_days=5):
    """Fetch last 5 valid trading days' NSE delivery % and return average per symbol."""
    totals = {}
    counts = {}
    fetched = 0
    d = end_day
    for _ in range(12):  # look back up to 12 calendar days to cover weekends/holidays
        if fetched >= num_days:
            break
        if d.weekday() < 5:  # Mon-Fri
            deliv_map = get_delivery(d)
            if deliv_map:
                fetched += 1
                for sym, val in deliv_map.items():
                    totals[sym] = totals.get(sym, 0.0) + val
                    counts[sym] = counts.get(sym, 0) + 1
        d -= timedelta(days=1)
    return {sym: round(totals[sym] / counts[sym], 2) for sym in totals if counts[sym] > 0}


def get_deals():
    deals = []
    for kind in ("bulk", "block"):
        df = nse_csv(f"https://nsearchives.nseindia.com/content/equities/{kind}.csv")
        if "Symbol" in df and "Client Name" in df:
            df = df.assign(Type=kind.title())
            deals += json.loads(df.drop(columns=["Remarks"], errors="ignore").to_json(orient="records"))
    return deals


def get_market_caps(symbols):
    """Yahoo se market cap (₹ Cr). Jo na mile wo blank rahega."""
    def one(sym):
        try:
            cap = yf.Ticker(f"{sym}.NS").fast_info["marketCap"]
            return sym, round(cap / 1e7, 2) if cap and cap > 0 else None
        except Exception:
            return sym, None

    with ThreadPoolExecutor(max_workers=8) as pool:
        caps = dict(pool.map(one, symbols))
    print(f"Market cap mila: {sum(v is not None for v in caps.values())}/{len(caps)}")
    return caps


def get_fii_dii():
    """NSE ka latest din ka FII/DII cash data (₹ Cr). Fail hone par None."""
    for host in ("https://www.nseindia.com", "https://www.nseindia.in"):
        try:
            web = requests.Session()
            web.headers.update({"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
                                "Accept": "application/json,text/html", "Referer": host + "/reports/fii-dii"})
            web.get(host + "/reports/fii-dii", timeout=15)
            r = web.get(host + "/api/fiidiiTradeReact", timeout=15)
            r.raise_for_status()
            row = {}
            for item in r.json():
                who = "FII" if item["category"].upper().startswith(("FII", "FPI")) else "DII"
                row["date"] = datetime.strptime(item["date"], "%d-%b-%Y").strftime("%Y-%m-%d")
                for key, col in (("buyValue", "Buy"), ("sellValue", "Sell"), ("netValue", "Net")):
                    row[f"{who} {col}"] = float(str(item[key]).replace(",", ""))
            if "FII Net" in row and "DII Net" in row:
                return row
        except Exception as e:
            print(f"FII/DII nahi mila ({host}): {e}")
    return None


def fii_dii_history():
    """Purani latest_scan.json ki history me aaj ka data jodta hai."""
    try:
        with open("latest_scan.json", encoding="utf-8") as f:
            rows = {r["date"]: r for r in json.load(f).get("fii_dii", [])}
    except (OSError, ValueError):
        rows = {}
    row = get_fii_dii()
    if row:
        rows[row["date"]] = row
    return [rows[d] for d in sorted(rows)[-2000:]]


# TradingView industry -> NSE jaisa sector naam
NSE_SECTOR_GROUPS = {
    'Chemicals': ['Chemicals: Specialty', 'Chemicals: Major Diversified', 'Chemicals: Agricultural', 'Industrial Specialties'],
    'Metals & Mining': ['Steel', 'Aluminum', 'Other Metals/Minerals', 'Precious Metals', 'Metal Fabrication'],
    'Capital Goods': ['Industrial Machinery', 'Electrical Products', 'Trucks/Construction/Farm Machinery', 'Aerospace & Defense', 'Building Products'],
    'Construction': ['Engineering & Construction'],
    'Construction Materials': ['Construction Materials'],
    'Automobile and Auto Components': ['Auto Parts: OEM', 'Motor Vehicles', 'Automotive Aftermarket'],
    'Healthcare': ['Pharmaceuticals: Major', 'Pharmaceuticals: Generic', 'Pharmaceuticals: Other', 'Biotechnology', 'Medical Specialties', 'Hospital/Nursing Management', 'Medical/Nursing Services', 'Services to the Health Industry', 'Medical Distributors'],
    'Information Technology': ['Information Technology Services', 'Packaged Software', 'Data Processing Services', 'Internet Software/Services', 'Computer Processing Hardware', 'Computer Communications', 'Computer Peripherals'],
    'Financial Services': ['Regional Banks', 'Major Banks', 'Savings Banks', 'Finance/Rental/Leasing', 'Investment Banks/Brokers', 'Investment Managers', 'Financial Conglomerates', 'Life/Health Insurance', 'Multi-Line Insurance', 'Specialty Insurance', 'Property/Casualty Insurance', 'Insurance Brokers/Services'],
    'Fast Moving Consumer Goods': ['Food: Specialty/Candy', 'Food: Meat/Fish/Dairy', 'Food: Major Diversified', 'Agricultural Commodities/Milling', 'Beverages: Alcoholic', 'Beverages: Non-Alcoholic', 'Tobacco', 'Household/Personal Care'],
    'Consumer Durables': ['Electronics/Appliances', 'Home Furnishings', 'Apparel/Footwear', 'Other Consumer Specialties', 'Homebuilding', 'Recreational Products', 'Tools & Hardware'],
    'Textiles': ['Textiles'],
    'Power': ['Electric Utilities', 'Alternative Power Generation'],
    'Oil, Gas & Consumable Fuels': ['Oil Refining/Marketing', 'Integrated Oil', 'Oil & Gas Production', 'Gas Distributors', 'Coal'],
    'Realty': ['Real Estate Development', 'Real Estate Investment Trusts'],
    'Consumer Services': ['Hotels/Resorts/Cruise lines', 'Restaurants', 'Specialty Stores', 'Internet Retail', 'Department Stores', 'Apparel/Footwear Retail', 'Other Consumer Services', 'Food Retail'],
    'Telecommunication': ['Major Telecommunications', 'Specialty Telecommunications', 'Wireless Telecommunications', 'Telecommunications Equipment'],
    'Media, Entertainment & Publication': ['Broadcasting', 'Movies/Entertainment', 'Publishing: Books/Magazines', 'Publishing: Newspapers', 'Advertising/Marketing Services', 'Media Conglomerates'],
    'Forest Materials': ['Pulp & Paper', 'Forest Products'],
    'Services': ['Air Freight/Couriers', 'Marine Shipping', 'Trucking', 'Railroads', 'Airlines', 'Other Transportation', 'Wholesale Distributors', 'Miscellaneous Commercial Services', 'Commercial Printing/Forms', 'Personnel Services'],
}
TV_TO_NSE = {tv: nse for nse, items in NSE_SECTOR_GROUPS.items() for tv in items}


def get_tradingview_sectors(symbols):
    """Saare NSE stocks ka sector ek hi request me (TradingView screener, unofficial)."""
    body = {"columns": ["name", "sector", "industry"], "range": [0, 6000], "markets": ["india"],
            "filter": [{"left": "exchange", "operation": "equal", "right": "NSE"}]}
    r = requests.post("https://scanner.tradingview.com/india/scan", json=body,
                      headers={"User-Agent": "Mozilla/5.0"}, timeout=30)
    r.raise_for_status()
    found = {str(n): TV_TO_NSE.get(ind) or ind or sec for n, sec, ind in (x["d"] for x in r.json()["data"])
             if ind or sec}
    # TradingView "&" aur "-" ki jagah "_" likhta hai
    return {s: found[k] for s in symbols for k in [s.replace("&", "_").replace("-", "_")] if k in found}


def get_sectors(symbols):
    """Sector: NSE Total Market list, baaki TradingView se, fail ho to pichla scan."""
    try:
        with open("latest_scan.json", encoding="utf-8") as f:
            sectors = {r["Symbol"]: r["Sector"] for r in json.load(f).get("stocks", []) if r.get("Sector")}
    except (OSError, ValueError):
        sectors = {}
    try:
        sectors.update(get_tradingview_sectors(symbols))
    except Exception as e:
        print(f"TradingView sector nahi mila: {e}")
    try:
        # NSE ki official list ko sabse upar rakho
        nse = nse_csv("https://nsearchives.nseindia.com/content/indices/ind_niftytotalmarket_list.csv")
        sectors.update({str(s).strip(): str(i).strip() for s, i in zip(nse["Symbol"], nse["Industry"])})
    except Exception as e:
        print(f"NSE sector list nahi mili: {e}")
    print(f"Sector mila: {sum(s in sectors for s in symbols)}/{len(symbols)}")
    return sectors


def multiyear_age(high, close):
    """2 saal+ purane high ke ±10% me ho to (umar saal, % doori), warna None."""
    if len(high) <= 504:
        return None
    old = high.iloc[:-504]
    top_pos = int(old.values.argmax())
    level = float(old.iloc[top_pos])
    gap = (float(close.iloc[-1]) / level - 1) * 100
    # pichle 2 saal me close is level se 10% se upar nahi gaya hona chahiye
    if abs(gap) <= 10 and close.iloc[-504:].max() <= level * 1.10:
        return round((len(high) - 1 - top_pos) / 252, 1), round(gap, 2)
    return None


def get_multiyear_breakouts(symbols):
    """Sirf 2Y high ke paas wale stocks ka 15 saal ka data mangwata hai.
    Jinka data nahi aata (Yahoo rate limit) unhe chhote batch me dobara mangwata hai."""
    found, pending = {}, [f"{s}.NS" for s in symbols]
    for attempt, size in enumerate((50, 20, 10)):
        if not pending:
            break
        if attempt:
            print(f"Multiyear retry {attempt}: {len(pending)} stocks")
            time.sleep(60 * attempt)
        failed = []
        for i in range(0, len(pending), size):
            batch = pending[i:i + size]
            try:
                data = yf.download(batch, period="15y", interval="1d", group_by="ticker",
                                   threads=True, progress=False)
            except Exception as e:
                print(f"Multiyear data nahi mila: {e}")
                failed += batch
                continue
            for ticker in batch:
                try:
                    hist = (data[ticker] if isinstance(data.columns, pd.MultiIndex) else data).dropna(subset=["High", "Close"])
                    if hist.empty:
                        failed.append(ticker)
                        continue
                    age = multiyear_age(hist["High"], hist["Close"])
                    if age:
                        found[ticker[:-3]] = age
                except KeyError:
                    failed.append(ticker)
            time.sleep(2)
        pending = failed
    print(f"Multiyear breakout: {len(found)} (maange {len(symbols)}, data nahi mila {len(pending)})")
    return found


def update_history(day, breadth, signals):
    try:
        with open("history.json", encoding="utf-8") as f:
            history = json.load(f)
    except (FileNotFoundError, ValueError):
        history = {}
    older = [d for d in history if d < day]
    previous = set(history[max(older)]["signals"]) if older else None
    history[day] = {"breadth": breadth, "signals": signals}
    history = {d: history[d] for d in sorted(history)[-250:]}
    with open("history.json", "w", encoding="utf-8") as f:
        json.dump(history, f)
    return previous, history


def analyse(sym, hist, nifty):
    n_days = len(hist)
    is_ipo = bool(n_days <= 250)
    c, h, l, o, v = (hist[k] for k in ["Close", "High", "Low", "Open", "Volume"])
    cmp, prev = float(c.iloc[-1]), float(c.iloc[-2])
    high_52w = float(h.iloc[-252:].max())
    below = (high_52w - cmp) / high_52w * 100

    # IPO Breakout: listed <= 250 trading days AND closing above prior all-time high
    prev_ath = float(h.iloc[:-1].max()) if n_days > 1 else cmp
    is_fresh_bo = bool(cmp > h.iloc[-253:-1].max()) if n_days >= 253 else bool(cmp > prev_ath)
    is_ipo_bo = bool(is_ipo and cmp > prev_ath)

    ema10 = c.ewm(span=10, adjust=False).mean()
    ema20 = c.ewm(span=20, adjust=False).mean()
    ema21 = float(c.ewm(span=21, adjust=False).mean().iloc[-1])
    ma50 = float(c.rolling(50).mean().iloc[-1]) if n_days >= 50 else np.nan
    ma200_series = c.rolling(200).mean() if n_days >= 200 else None
    ma200 = float(ma200_series.iloc[-1]) if ma200_series is not None else np.nan

    vol = float(v.iloc[-1])
    avg_vol = float(v.iloc[-21:-1].mean()) if n_days >= 21 else float(v.iloc[:-1].mean())

    # Weekly Volume ratio: last 5 trading days total vs prior 10-week (50-day) average weekly volume
    week_vol = float(v.iloc[-5:].sum())
    if n_days >= 55:
        prev_10w_avg = float(v.iloc[-55:-5].sum() / 10.0)
    elif n_days > 10:
        prev_weeks = (n_days - 5) / 5.0
        prev_10w_avg = float(v.iloc[:-5].sum() / prev_weeks) if prev_weeks > 0 else 0.0
    else:
        prev_10w_avg = 0.0
    weekly_vol_ratio = round(week_vol / prev_10w_avg, 2) if prev_10w_avg > 0 else 0.0

    last_10 = c.diff().iloc[-11:-1]
    down_vol = v.iloc[-11:-1][last_10 < 0]
    max_down = float(down_vol.max()) if not down_vol.empty else 0.0

    def raw_rs(end):
        idx_end = end if abs(end) <= n_days else -n_days
        base = float(c.iloc[idx_end])
        r63 = pct(base, float(c.iloc[max(-n_days, idx_end - 63)]))
        r126 = pct(base, float(c.iloc[max(-n_days, idx_end - 126)]))
        return 0.6 * r63 + 0.4 * r126

    tr = pd.concat([h - l, (h - c.shift()).abs(), (l - c.shift()).abs()], axis=1).max(axis=1)
    d_rsi = rsi(c)
    w_series = c.resample("W-FRI").last().dropna()
    w_rsi = rsi(w_series) if len(w_series) >= 15 else pd.Series([np.nan])
    fractals = h[h == h.rolling(5, center=True).max()]

    def crossed(level):
        return bool(cmp > level and prev <= level)

    # VCP (simple): range aur volume dono sikud rahe hon, price high ke paas
    is_vcp = bool(n_days >= 50 and pd.notna(ma50)
                  and tr.iloc[-10:].mean() < 0.7 * tr.iloc[-50:].mean()
                  and v.iloc[-10:].mean() < v.iloc[-50:].mean()
                  and cmp > ma50 and below <= 15)
    # 3-Day Tight (last 3 closes 1.5% range ke andar)
    is_tight3 = bool((c.iloc[-3:].max() - c.iloc[-3:].min()) / cmp * 100 <= 1.5)
    # Inside Bar (aaj ka high-low pichle din ke andar)
    is_inside_bar = bool(h.iloc[-1] <= h.iloc[-2] and l.iloc[-1] >= l.iloc[-2])
    # NR7 (aaj ki range last 7 din me sabse chhoti)
    day_range = h - l
    is_nr7 = bool(day_range.iloc[-1] <= day_range.iloc[-7:].min())

    rs_high = False
    if nifty is not None:
        line = (naive(c) / nifty.reindex(naive(c).index).ffill()).iloc[-252:]
        # RS line naye high par, price abhi 52W high ke neeche
        rs_high = bool(line.iloc[-1] >= line.max() and cmp < high_52w and cmp <= prev_ath)

    def ma_sym(m):
        if pd.isna(m):
            return "—"
        return "✅" if cmp > m else "❌"

    return {
        "Symbol": sym,
        "is_ipo": is_ipo,
        "is_ipo_bo": is_ipo_bo,
        "is_vcp": is_vcp,
        "is_tight3": is_tight3,
        "is_inside_bar": is_inside_bar,
        "is_nr7": is_nr7,
        "is_rs_line_high": rs_high,
        **{f"dma{n}": bool(n_days >= n and cmp > c.iloc[-n:].mean()) for n in (20, 50, 100, 200)},
        "advance": bool(cmp > prev),
        "decline": bool(cmp < prev),
        "new_high": bool(h.iloc[-1] >= high_52w),
        "new_low": bool(l.iloc[-1] <= l.iloc[-252:].min()),
        "Price (₹)": round(cmp, 2),
        "1D (%)": round(pct(cmp, prev), 2),
        "pct_below_52w": round(below, 2),
        "is_fresh_bo": is_fresh_bo,
        "Daily Vol": round(vol / avg_vol, 2) if avg_vol > 0 else 0.0,
        "Weekly Vol": weekly_vol_ratio,
        "Day Turnover (Cr)": round(float(c.iloc[-1] * v.iloc[-1]) / 1e7, 2),
        # 1 hafta = 5, 1 mahina = 21 trading days: total, badhne wale din, girne wale din
        **{f"{kind} {tag} (Cr)": round(float((c * v).where(mask, 0).iloc[-days:].sum()) / 1e7, 2)
           for tag, days in (("1W", 5), ("1M", 21))
           for kind, mask in (("TO", c.notna()), ("Up", c.diff() > 0), ("Down", c.diff() < 0))},
        "Turnover (Cr)": round(float((c * v).iloc[-20:].mean()) / 1e7, 2),
        "1M (%)": round(pct(cmp, float(c.iloc[max(-n_days, -22)])), 2),
        "From 50MA (%)": round(pct(cmp, ma50), 2) if pd.notna(ma50) else 0.0,
        "ATR (%)": round(float(tr.rolling(14).mean().iloc[-1]) / cmp * 100, 2),
        "Near_2Y_High": bool(n_days > 5 and c.iloc[-1] >= h.max() * 0.8),
        "Raw_RS": raw_rs(-1),
        "Raw_RS_Old": raw_rs(-22) if n_days >= 22 else raw_rs(-1),
        "EMA (10/21/50/200)": " ".join(ma_sym(m) for m in (
            float(ema10.iloc[-1]), ema21,
            float(c.ewm(span=50, adjust=False).mean().iloc[-1]) if n_days >= 50 else np.nan,
            float(c.ewm(span=200, adjust=False).mean().iloc[-1]) if n_days >= 200 else np.nan)),
        "above_21": bool(cmp > ema21),
        "above_10": bool(cmp > ema10.iloc[-1]),
        "EMA10": round(float(ema10.iloc[-1]), 2),
        "is_stage2": bool(n_days >= 221 and pd.notna(ma50) and pd.notna(ma200)
                          and cmp > ma50 > ma200 and ma200 >= ma200_series.iloc[-21] and below <= 25),
        "is_pocket_pivot": bool(cmp > prev and max_down > 0 and vol > max_down),
        "EMA21": round(ema21, 2),
        "MA50": round(float(c.ewm(span=50, adjust=False).mean().iloc[-1]), 2) if n_days >= 50 else 0.0,  # EMA 50
        "MA200": round(float(c.ewm(span=200, adjust=False).mean().iloc[-1]), 2) if n_days >= 200 else 0.0,  # EMA 200
        "d_rsi": round(float(d_rsi.iloc[-1]), 1) if pd.notna(d_rsi.iloc[-1]) else 50.0,
        "w_rsi": round(float(w_rsi.iloc[-1]), 1) if pd.notna(w_rsi.iloc[-1]) else 50.0,
        "d_rsi_above_ma": bool(pd.notna(d_rsi.iloc[-1]) and d_rsi.iloc[-1] > d_rsi.rolling(14).mean().iloc[-1]),
        "Gap (%)": round(pct(float(o.iloc[-1]), prev), 2),
        "is_ema_cross_10_20": bool(ema10.iloc[-1] > ema20.iloc[-1] and ema10.iloc[-2] <= ema20.iloc[-2]),
        "is_darvas_bo": crossed(h.iloc[-21:-1].max()) if n_days >= 21 else False,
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
        lines.append("No fresh 52W breakout matched today.")
    else:
        lines.append("🔥 *Top 52W Breakouts:*")
        for _, r in bo_df.iterrows():
            lines.append(f"• *{r['Symbol']}* — ₹{r['Price (₹)']} ({r['1D (%)']:+}%) | "
                         f"RS: `{r['RS (100)']}` | Vol: `{r['Daily Vol']}x`")
    try:
        resp = requests.post(
            f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage",
            json={"chat_id": TELEGRAM_CHAT_ID, "text": "\n".join(lines), "parse_mode": "Markdown"},
            timeout=20)
        print("Telegram Status:", resp.status_code)
        if not resp.ok:
            print("Telegram Response:", resp.text)
    except Exception as e:
        print("Telegram Error:", type(e).__name__)


def main():
    symbols = get_all_nse_symbols()
    rows, errors, last_day = [], 0, None
    try:
        nifty = naive(yf.Ticker("^NSEI").history(period="2y")["Close"].dropna())
        nifty.index = nifty.index.normalize()
        if nifty.empty:
            nifty = None
    except Exception as e:
        print("Nifty data nahi mila:", e)
        nifty = None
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
                if len(hist) >= 5:
                    rows.append(analyse(ticker[:-3], hist, nifty))
                    day = hist.index[-1].date()
                    last_day = day if last_day is None else max(last_day, day)
            except Exception as e:
                errors += 1
                print(f"{ticker}: {e}")

    if not rows:
        raise SystemExit("No valid data found.")

    df = pd.DataFrame(rows)
    for new, raw in (("RS (100)", "Raw_RS"), ("RS_Old", "Raw_RS_Old")):
        df[new] = (df[raw].rank(pct=True) * 100).round().astype(int).clip(1, 100)
    df["RS Δ"] = df["RS (100)"] - df["RS_Old"]
    flags = ["dma20", "dma50", "dma100", "dma200", "advance", "decline", "new_high", "new_low"]
    breadth = {"total": len(df), **{k: int(df[k].sum()) for k in flags}}
    multi = get_multiyear_breakouts(df.loc[df["Near_2Y_High"], "Symbol"].tolist())
    delivery = get_delivery(last_day)
    df["Deliv %"] = df["Symbol"].map(delivery)
    df["is_high_delivery"] = df["Deliv %"] >= 50
    weekly_delivery = get_weekly_delivery(last_day, num_days=5)
    df["Weekly Deliv %"] = df["Symbol"].map(weekly_delivery)
    df["Mcap (Cr)"] = df["Symbol"].map(get_market_caps(df["Symbol"].tolist()))
    df["is_multiyear_bo"] = df["Symbol"].isin(multi)
    df["Old High (Yrs)"] = df["Symbol"].map({k: v[0] for k, v in multi.items()})
    df["vs Old High (%)"] = df["Symbol"].map({k: v[1] for k, v in multi.items()})
    df = df.drop(columns=["Near_2Y_High"])
    df["Sector"] = df["Symbol"].map(get_sectors(df["Symbol"].tolist()))
    base = df[(df["pct_below_52w"] <= 25) & (df["Daily Vol"] >= 1)
              & (df["RS (100)"] >= 60) & (df["Turnover (Cr)"] >= 5)]
    previous, history = update_history(last_day.isoformat(), breadth, base["Symbol"].tolist())
    new = set() if previous is None else set(base["Symbol"]) - previous
    df["is_new"] = df["Symbol"].isin(new)
    save = df.drop(columns=["Raw_RS", "Raw_RS_Old", "RS_Old", *flags])
    save = save.sort_values(["RS (100)", "Daily Vol"], ascending=False).reset_index(drop=True)


    scan_time = datetime.now(IST).strftime("%d %b %Y, %I:%M %p IST")
    payload = {"updated_at": scan_time, "total_scanned": len(df), "breadth": breadth,
               "deals": get_deals(),
               "fii_dii": fii_dii_history(),
               "history": [{"date": d, **x["breadth"]} for d, x in history.items()],
               "stocks": json.loads(save.to_json(orient="records"))}
    with open("latest_scan.json", "w", encoding="utf-8") as f:
        json.dump(payload, f)
    print(f"Scanned {len(df)}, saved {len(save)}, errors {errors}")

    top = save[(save["RS (100)"] >= 65) & (save["Daily Vol"] >= 1) & (save["Turnover (Cr)"] >= 5)]
    send_telegram_alert(top, len(df), scan_time)


if __name__ == "__main__":
    main()
