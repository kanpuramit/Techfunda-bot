import io
import requests
import yfinance as yf
import pandas as pd
import streamlit as st

st.set_page_config(page_title="TechnoFunda Scanner", page_icon="📊", layout="wide")

st.title("📊 All-NSE TechnoFunda Breakout Scanner")
st.caption("Weekly 52W Breakout • Volume Spike • Relative Strength • Fundamentals")

# Sidebar Filters
st.sidebar.header("⚙️ Scan Filters")
near_52w_pct = st.sidebar.slider("52W High ke andar (%)", 1.0, 25.0, 10.0, 0.5)
min_vol_ratio = st.sidebar.slider("Min Weekly Vol Ratio (vs 10W Avg)", 0.5, 5.0, 1.2, 0.1)
min_rs_diff = st.sidebar.slider("Min RS vs Nifty 50 (26W %)", -10.0, 40.0, 5.0, 1.0)
min_rev_growth = st.sidebar.slider("Min YoY Revenue Growth (%)", 0.0, 50.0, 10.0, 1.0)
min_earn_growth = st.sidebar.slider("Min YoY Earnings Growth (%)", 0.0, 50.0, 10.0, 1.0)

show_all_tech = st.sidebar.checkbox(
    "Show all Technical hits (even if Rev/PAT is N/A)",
    value=True
)

max_stocks = st.sidebar.number_input(
    "Test limit (0 = All NSE ~2600+ stocks)",
    min_value=0,
    max_value=3500,
    value=0,
    step=50,
    help="Poore NSE ke liye 0 rakhein, tez test ke liye 200 daal sakte hain."
)

@st.cache_data(ttl=86400)
def get_all_nse_symbols():
    url = "https://nsearchives.nseindia.com/content/equities/EQUITY_L.csv"
    headers = {"User-Agent": "Mozilla/5.0"}
    r = requests.get(url, headers=headers, timeout=20)
    r.raise_for_status()
    df = pd.read_csv(io.StringIO(r.text))
    return [s.strip() for s in df["SYMBOL"].dropna().tolist()]

@st.cache_data(ttl=3600)
def get_nifty_26w_return():
    nifty = yf.Ticker("^NSEI").history(period="1y", interval="1wk")
    if len(nifty) >= 27:
        return ((nifty["Close"].iloc[-1] - nifty["Close"].iloc[-27]) / nifty["Close"].iloc[-27]) * 100
    return 0.0

if st.button("🚀 Start Scan", type="primary", use_container_width=True):
    with st.spinner("NSE stock list fetch ho rahi hai..."):
        symbols = get_all_nse_symbols()
        if max_stocks > 0:
            symbols = symbols[:int(max_stocks)]
        nifty_ret = get_nifty_26w_return()

    st.info(f"Scanning **{len(symbols)}** NSE stocks (Nifty 26W Return: {nifty_ret:.2f}%)...")

    progress = st.progress(0)
    status = st.empty()
    tech_hits = []
    batch_size = 50
    total_batches = (len(symbols) + batch_size - 1) // batch_size

    # Step 1: Technical Scan
    for idx, i in enumerate(range(0, len(symbols), batch_size)):
        batch = [f"{s}.NS" for s in symbols[i:i + batch_size]]
        status.text(f"Technical Scan: Batch {idx + 1} / {total_batches}")
        try:
            data = yf.download(
                batch,
                period="2y",
                interval="1wk",
                group_by="ticker",
                threads=True,
                progress=False
            )
        except Exception:
            progress.progress((idx + 1) / total_batches)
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
                if not ((pct_below_52w <= near_52w_pct) or (cmp > prev_52w_high)):
                    continue

                curr_wk_vol = float(hist["Volume"].iloc[-1])
                avg_10w_vol = float(hist["Volume"].iloc[-11:-1].mean())
                vol_ratio = round(curr_wk_vol / avg_10w_vol, 2) if avg_10w_vol > 0 else 0
                if vol_ratio < min_vol_ratio:
                    continue

                close_26w = float(hist["Close"].iloc[-27])
                if close_26w <= 0:
                    continue
                stock_26w_ret = ((cmp - close_26w) / close_26w) * 100
                rs_score = round(stock_26w_ret - nifty_ret, 2)
                if rs_score < min_rs_diff:
                    continue

                tag = "🔥 FRESH 52W BO" if cmp > prev_52w_high else f"Near 52W (-{pct_below_52w}%)"
                tech_hits.append((sym, cmp, tag, vol_ratio, rs_score))
            except Exception:
                continue

        progress.progress((idx + 1) / total_batches)

    # Step 2: Fundamental Filter (N/A safe - stock gayab nahi hoga)
    status.text(f"Checking Fundamentals on {len(tech_hits)} technical hits...")
    final_rows = []
    for sym, cmp, tag, vol_ratio, rs_score in tech_hits:
        rev_g, earn_g = None, None
        try:
            info = yf.Ticker(f"{sym}.NS").info
            if info.get("revenueGrowth") is not None:
                rev_g = round(info.get("revenueGrowth") * 100, 2)
            if info.get("earningsGrowth") is not None:
                earn_g = round(info.get("earningsGrowth") * 100, 2)
        except Exception:
            pass

        passes_funda = (
            (rev_g is not None and rev_g >= min_rev_growth) and
            (earn_g is not None and earn_g >= min_earn_growth)
        )

        if passes_funda or show_all_tech:
            final_rows.append({
                "Symbol": sym,
                "Price (₹)": cmp,
                "Status": tag,
                "Vol Ratio (10W)": vol_ratio,
                "RS vs Nifty (%)": rs_score,
                "Rev Growth (%)": rev_g if rev_g is not None else "N/A",
                "PAT Growth (%)": earn_g if earn_g is not None else "N/A",
                "Funda Match": "✅" if passes_funda else "⚠️ Check"
            })

    status.empty()
    progress.empty()

    c1, c2, c3 = st.columns(3)
    c1.metric("Stocks Scanned", len(symbols))
    c2.metric("Technical Pass", len(tech_hits))
    c3.metric("Shown in Table", len(final_rows))

    if final_rows:
        df_res = pd.DataFrame(final_rows).sort_values("RS vs Nifty (%)", ascending=False)
        st.dataframe(df_res, use_container_width=True, hide_index=True)

        csv = df_res.to_csv(index=False).encode("utf-8")
        st.download_button(
            "⬇️ Download CSV",
            csv,
            "technofunda_scan.csv",
            "text/csv",
            use_container_width=True
        )
    else:
        st.warning("Abhi diye gaye filters par koi stock match nahi hua. Sidebar se filters thode loose karke try karein.")
        
