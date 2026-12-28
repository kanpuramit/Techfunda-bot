import io
import requests
import yfinance as yf
import pandas as pd
import numpy as np
import streamlit as st
import plotly.graph_objects as go
from plotly.subplots import make_subplots

st.set_page_config(page_title="TechnoFunda Pro Scanner", page_icon="🚀", layout="wide")

# ---------------------------------------------------------
# CUSTOM THEME: PURPLE / RED / BLUE GRADIENT
# ---------------------------------------------------------
st.markdown("""
<style>
    .stApp {
        background: linear-gradient(135deg, #0d0b2e 0%, #241046 42%, #3a0f2e 78%, #121b40 100%);
        color: #f4f3ff;
    }
    section[data-testid="stSidebar"] {
        background: linear-gradient(180deg, #110d30 0%, #22103d 60%, #2f0e28 100%);
        border-right: 1px solid rgba(168, 85, 247, 0.35);
    }
    .stButton > button[kind="primary"] {
        background: linear-gradient(90deg, #2563eb 0%, #7c3aed 50%, #e11d48 100%);
        color: white;
        border: none;
        border-radius: 12px;
        font-weight: 700;
        padding: 0.6rem 1.2rem;
        box-shadow: 0 4px 15px rgba(124, 58, 237, 0.45);
    }
    .stock-card {
        background: linear-gradient(145deg, rgba(23, 20, 62, 0.92), rgba(52, 16, 48, 0.85));
        border: 1px solid rgba(139, 92, 246, 0.45);
        border-radius: 14px;
        padding: 14px 16px;
        margin-bottom: 12px;
        box-shadow: 0 4px 18px rgba(0, 0, 0, 0.35);
    }
    .badge {
        display: inline-block;
        padding: 2px 9px;
        border-radius: 999px;
        font-size: 11px;
        font-weight: 600;
        margin-right: 6px;
        margin-top: 4px;
    }
    .badge-bo { background: rgba(225, 29, 72, 0.25); color: #fda4af; border: 1px solid #f43f5e; }
    .badge-pp { background: rgba(59, 130, 246, 0.25); color: #93c5fd; border: 1px solid #3b82f6; }
    .badge-s2 { background: rgba(168, 85, 247, 0.25); color: #d8b4fe; border: 1px solid #a855f7; }
    .badge-ema { background: rgba(16, 185, 129, 0.22); color: #6ee7b7; border: 1px solid #10b981; }
    .rs-box {
        background: linear-gradient(90deg, #2563eb, #7c3aed);
        color: #fff;
        padding: 2px 10px;
        border-radius: 8px;
        font-weight: 700;
        font-size: 13px;
    }
    h1, h2, h3, label, .stCaption {
        color: #f4f3ff !important;
    }
    div[data-testid="stMetric"] {
        background: rgba(20, 17, 54, 0.72);
        border: 1px solid rgba(168, 85, 247, 0.35);
        border-radius: 12px;
        padding: 10px 14px;
    }
</style>
""", unsafe_allow_html=True)

st.title("🚀 TechnoFunda Pro Scanner")
st.caption("All-NSE Technical Breakout • Pocket Pivot • RS Δ • Sector Strength")

# Top Main Mode Switch (ScreeningMantis style)
main_mode = st.radio(
    "Mode",
    ["📈 Stocks", "🧭 Sectors"],
    horizontal=True,
    label_visibility="collapsed"
)

# NSE Sectoral Indices Map
SECTOR_INDICES = {
    "Nifty Bank": "^NSEBANK",
    "Nifty IT": "^CNXIT",
    "Nifty Pharma": "^CNXPHARMA",
    "Nifty Auto": "^CNXAUTO",
    "Nifty Metal": "^CNXMETAL",
    "Nifty Energy": "^CNXENERGY",
    "Nifty FMCG": "^CNXFMCG",
    "Nifty Realty": "^CNXREALTY",
    "Nifty PSU Bank": "^CNXPSUBANK",
    "Nifty Media": "^CNXMEDIA",
}

@st.cache_data(ttl=86400)
def get_all_nse_symbols():
    url = "https://nsearchives.nseindia.com/content/equities/EQUITY_L.csv"
    headers = {"User-Agent": "Mozilla/5.0"}
    r = requests.get(url, headers=headers, timeout=20)
    r.raise_for_status()
    df = pd.read_csv(io.StringIO(r.text))
    return [s.strip() for s in df["SYMBOL"].dropna().tolist()]

def compute_rsi(series, period=14):
    delta = series.diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    avg_gain = gain.ewm(alpha=1/period, min_periods=period, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1/period, min_periods=period, adjust=False).mean()
    rs = avg_gain / avg_loss.replace(0, np.nan)
    return 100 - (100 / (1 + rs))

@st.cache_data(ttl=1800)
def fetch_sector_analysis():
    rows = []
    for name, ticker in SECTOR_INDICES.items():
        try:
            hist = yf.Ticker(ticker).history(period="1y", interval="1d").dropna()
            if len(hist) < 70:
                continue
            close = hist["Close"]
            cmp = round(float(close.iloc[-1]), 2)
            r_1d = round(((cmp - float(close.iloc[-2])) / float(close.iloc[-2])) * 100, 2)
            r_1w = round(((cmp - float(close.iloc[-6])) / float(close.iloc[-6])) * 100, 2)
            r_1m = round(((cmp - float(close.iloc[-22])) / float(close.iloc[-22])) * 100, 2)
            r_3m = round(((cmp - float(close.iloc[-64])) / float(close.iloc[-64])) * 100, 2)
            ma20 = float(close.rolling(20).mean().iloc[-1])
            ma50 = float(close.rolling(50).mean().iloc[-1])
            raw_rs = (0.6 * r_3m) + (0.4 * r_1m)
            trend = "🔥 Leading" if (cmp > ma20 > ma50) else ("📈 Improving" if cmp > ma50 else "❄️ Weak")
            rows.append({
                "Sector": name,
                "Level": cmp,
                "1D (%)": r_1d,
                "1W (%)": r_1w,
                "1M (%)": r_1m,
                "3M (%)": r_3m,
                "Raw_RS": raw_rs,
                "Trend": trend
            })
        except Exception:
            continue
    if not rows:
        return pd.DataFrame()
    df = pd.DataFrame(rows)
    df["RS (100)"] = (df["Raw_RS"].rank(pct=True) * 100).round(0).astype(int).clip(1, 100)
    return df.sort_values("RS (100)", ascending=False).drop(columns=["Raw_RS"]).reset_index(drop=True)

@st.cache_data(ttl=1800)
def fetch_stock_daily_chart(symbol):
    df = yf.Ticker(f"{symbol}.NS").history(period="1y", interval="1d")
    if df.empty:
        return df
    df["EMA21"] = df["Close"].ewm(span=21, adjust=False).mean()
    df["MA50"] = df["Close"].rolling(50).mean()
    df["MA200"] = df["Close"].rolling(200).mean()
    df["RSI"] = compute_rsi(df["Close"], 14)
    df["RSI_MA"] = df["RSI"].rolling(14).mean()
    return df

# Session State
if "scan_df" not in st.session_state:
    st.session_state.scan_df = None
if "total_scanned" not in st.session_state:
    st.session_state.total_scanned = 0
if "selected_stock" not in st.session_state:
    st.session_state.selected_stock = None

# =========================================================
# MODE 1: SECTORS ANALYSIS
# =========================================================
if main_mode == "🧭 Sectors":
    st.subheader("🧭 NSE Sector Strength Leaderboard")
    st.caption("Top performing sectors ranked by weighted 1M + 3M momentum (RS 1–100 scale).")
    if st.button("🔄 Refresh Sector Data", type="primary"):
        fetch_sector_analysis.clear()

    with st.spinner("Sector indices analyze ho rahe hain..."):
        sec_df = fetch_sector_analysis()

    if not sec_df.empty:
        c1, c2, c3 = st.columns(3)
        c1.metric("Top Sector", sec_df.iloc[0]["Sector"])
        c2.metric("Best 1M Return", f"{sec_df['1M (%)'].max()}%")
        c3.metric("Strongest 1D", f"{sec_df['1D (%)'].max()}%")

        # Bar chart (Purple-Blue-Red)
        fig = go.Figure(go.Bar(
            x=sec_df["Sector"],
            y=sec_df["1M (%)"],
            marker=dict(
                color=sec_df["1M (%)"],
                colorscale=[[0, "#e11d48"], [0.5, "#7c3aed"], [1, "#3b82f6"]],
            ),
            text=[f"{v}%" for v in sec_df["1M (%)"]],
            textposition="outside"
        ))
        fig.update_layout(
            title="Sector 1-Month Performance (%)",
            template="plotly_dark",
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            height=380,
            margin=dict(l=10, r=10, t=40, b=10)
        )
        st.plotly_chart(fig, use_container_width=True)
        st.dataframe(sec_df, use_container_width=True, hide_index=True)
    else:
        st.warning("Sector data abhi fetch nahi ho paya.")

# =========================================================
# MODE 2: STOCKS SCANNER
# =========================================================
else:
    st.sidebar.header("⚙️ Pro Filters")
    setup_tab = st.sidebar.radio(
        "Setup Focus",
        ["All Passed", "Just Broke Out", "Basing (Near High)"]
    )
    near_52w_pct = st.sidebar.slider("52W High ke andar (%)", 1.0, 35.0, 20.0, 0.5)
    min_daily_vol = st.sidebar.slider("Min Daily Vol Ratio (20D)", 0.5, 5.0, 1.0, 0.1)
    min_rs_rating = st.sidebar.slider("Min RS Rating (1–100)", 1, 100, 65, 1)
    only_stage2 = st.sidebar.checkbox("Only Stage 2 (Minervini Trend)", value=False)
    only_above_21ema = st.sidebar.checkbox("Only Above 21 EMA", value=False)
    only_pocket_pivot = st.sidebar.checkbox("Only Pocket Pivot", value=False)

    max_stocks = st.sidebar.number_input(
        "Scan limit (0 = All NSE ~2600+)",
        min_value=0,
        max_value=3500,
        value=0,
        step=100
    )

    def run_technical_scan():
        with st.spinner("NSE stock list fetch ho rahi hai..."):
            symbols = get_all_nse_symbols()
            if max_stocks > 0:
                symbols = symbols[:int(max_stocks)]

        progress = st.progress(0)
        status = st.empty()
        all_candidates = []
        batch_size = 50
        total_batches = (len(symbols) + batch_size - 1) // batch_size

        for idx, i in enumerate(range(0, len(symbols), batch_size)):
            batch = [f"{s}.NS" for s in symbols[i:i + batch_size]]
            status.text(f"Scanning Batch {idx + 1} / {total_batches}...")
            try:
                data = yf.download(
                    batch,
                    period="2y",
                    interval="1d",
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
                    if len(hist) < 220:
                        continue

                    close = hist["Close"]
                    high = hist["High"]
                    low = hist["Low"]
                    vol = hist["Volume"]
                    cmp = round(float(close.iloc[-1]), 2)
                    prev_c = float(close.iloc[-2])
                    chg_1d = round(((cmp - prev_c) / prev_c) * 100, 2) if prev_c > 0 else 0.0

                    # 52W High
                    prev_52w_high = float(high.iloc[-253:-1].max())
                    curr_52w_high = float(high.iloc[-252:].max())
                    if curr_52w_high <= 0:
                        continue
                    pct_below_52w = round(((curr_52w_high - cmp) / curr_52w_high) * 100, 2)
                    is_fresh_bo = cmp > prev_52w_high

                    # Moving Averages
                    ema21 = float(close.ewm(span=21, adjust=False).mean().iloc[-1])
                    ma50 = float(close.rolling(50).mean().iloc[-1])
                    ma200 = float(close.rolling(200).mean().iloc[-1])
                    ma200_prev = float(close.rolling(200).mean().iloc[-21])

                    above_21 = cmp > ema21
                    above_50 = cmp > ma50
                    above_200 = cmp > ma200
                    ma_check = f"{'✅' if above_21 else '❌'} {'✅' if above_50 else '❌'} {'✅' if above_200 else '❌'}"
                    dist_50ma = round(((cmp - ma50) / ma50) * 100, 2) if ma50 > 0 else 0.0

                    # Stage 2 Check
                    is_stage2 = (cmp > ma50 > ma200) and (ma200 >= ma200_prev) and (pct_below_52w <= 25.0)

                    # Daily Volume Ratio (20D Avg)
                    curr_vol = float(vol.iloc[-1])
                    avg_20d_vol = float(vol.iloc[-21:-1].mean())
                    daily_vol_ratio = round(curr_vol / avg_20d_vol, 2) if avg_20d_vol > 0 else 0.0

                    # Pocket Pivot: Up day & volume > max down-day volume in last 10 days
                    last_10 = hist.iloc[-11:-1]
                    down_vols = last_10[last_10["Close"] < last_10["Close"].shift(1)]["Volume"]
                    max_down_vol = float(down_vols.max()) if not down_vols.empty else 0.0
                    is_pocket_pivot = (cmp > prev_c) and (curr_vol > max_down_vol) and (max_down_vol > 0)

                    # Returns & ATR%
                    c_1m = float(close.iloc[-22]) if len(close) >= 22 else float(close.iloc[0])
                    ret_1m = round(((cmp - c_1m) / c_1m) * 100, 2) if c_1m > 0 else 0.0

                    c_3m = float(close.iloc[-64]) if len(close) >= 64 else float(close.iloc[0])
                    c_6m = float(close.iloc[-127]) if len(close) >= 127 else float(close.iloc[0])
                    ret_3m = ((cmp - c_3m) / c_3m) * 100 if c_3m > 0 else 0
                    ret_6m = ((cmp - c_6m) / c_6m) * 100 if c_6m > 0 else 0
                    raw_rs = (0.6 * ret_3m) + (0.4 * ret_6m)

                    # 1 month ago raw RS (for RS Δ calculation)
                    c_4m = float(close.iloc[-85]) if len(close) >= 85 else float(close.iloc[0])
                    c_7m = float(close.iloc[-148]) if len(close) >= 148 else float(close.iloc[0])
                    ret_3m_old = ((c_1m - c_4m) / c_4m) * 100 if c_4m > 0 else 0
                    ret_6m_old = ((c_1m - c_7m) / c_7m) * 100 if c_7m > 0 else 0
                    raw_rs_old = (0.6 * ret_3m_old) + (0.4 * ret_6m_old)

                    prev_close = close.shift(1)
                    tr = pd.concat([
                        high - low,
                        (high - prev_close).abs(),
                        (low - prev_close).abs()
                    ], axis=1).max(axis=1)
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

            progress.progress((idx + 1) / total_batches)

        status.empty()
        progress.empty()

        if not all_candidates:
            st.warning("Koi valid stock data nahi mila.")
            return

        df_all = pd.DataFrame(all_candidates)
        df_all["RS (100)"] = (df_all["Raw_RS"].rank(pct=True) * 100).round(0).astype(int).clip(1, 100)
        df_all["RS_Old"] = (df_all["Raw_RS_Old"].rank(pct=True) * 100).round(0).astype(int).clip(1, 100)
        df_all["RS Δ"] = df_all["RS (100)"] - df_all["RS_Old"]

        st.session_state.scan_df = df_all
        st.session_state.total_scanned = len(symbols)
        st.session_state.selected_stock = None

    # ---------------- DETAIL PAGE ----------------
    if st.session_state.selected_stock and st.session_state.scan_df is not None:
        sym = st.session_state.selected_stock
        row = st.session_state.scan_df[st.session_state.scan_df["Symbol"] == sym].iloc[0]

        if st.button("⬅️ Back to Scanner"):
            st.session_state.selected_stock = None
            st.rerun()

        st.subheader(f"📈 {sym} — Technical Chart & Setup")
        d1, d2, d3, d4, d5 = st.columns(5)
        d1.metric("Price", f"₹{row['Price (₹)']}", f"{row['1D (%)']}%")
        d2.metric("RS (100)", f"{row['RS (100)']}", f"Δ {row['RS Δ']:+d}")
        d3.metric("Daily Vol (20D)", f"{row['Daily Vol']}x")
        d4.metric("1M Return", f"{row['1M (%)']}%")
        d5.metric("From 50MA", f"{row['From 50MA (%)']}%")

        st.markdown(
            f"**EMA21:** `₹{row['EMA21']}` | **50 SMA:** `₹{row['MA50']}` | **200 SMA:** `₹{row['MA200']}` | "
            f"**ATR:** `{row['ATR (%)']}%` • [TradingView ↗](https://www.tradingview.com/chart/?symbol=NSE%3A{sym})"
        )

        with st.spinner(f"{sym} chart load ho raha hai..."):
            chart_df = fetch_stock_daily_chart(sym)

        if not chart_df.empty:
            fig = make_subplots(
                rows=3, cols=1, shared_xaxes=True, vertical_spacing=0.04,
                row_heights=[0.55, 0.2, 0.25],
                subplot_titles=(f"{sym} Price & 21 EMA / 50 / 200 SMA", "Volume", "RSI (14) vs MA (14)")
            )
            fig.add_trace(go.Candlestick(
                x=chart_df.index, open=chart_df["Open"], high=chart_df["High"],
                low=chart_df["Low"], close=chart_df["Close"], name="Price"
            ), row=1, col=1)
            fig.add_trace(go.Scatter(x=chart_df.index, y=chart_df["EMA21"], name="21 EMA", line=dict(color="#38bdf8", width=1.5)), row=1, col=1)
            fig.add_trace(go.Scatter(x=chart_df.index, y=chart_df["MA50"], name="50 SMA", line=dict(color="#a855f7", width=1.7)), row=1, col=1)
            fig.add_trace(go.Scatter(x=chart_df.index, y=chart_df["MA200"], name="200 SMA", line=dict(color="#f43f5e", width=1.9)), row=1, col=1)

            vol_colors = ["#10b981" if c >= o else "#f43f5e" for c, o in zip(chart_df["Close"], chart_df["Open"])]
            fig.add_trace(go.Bar(x=chart_df.index, y=chart_df["Volume"], name="Volume", marker_color=vol_colors), row=2, col=1)

            fig.add_trace(go.Scatter(x=chart_df.index, y=chart_df["RSI"], name="RSI(14)", line=dict(color="#c084fc", width=1.5)), row=3, col=1)
            fig.add_trace(go.Scatter(x=chart_df.index, y=chart_df["RSI_MA"], name="RSI MA(14)", line=dict(color="#fb7185", width=1.4)), row=3, col=1)
            fig.add_hline(y=70, line_dash="dash", line_color="#f43f5e", row=3, col=1)
            fig.add_hline(y=50, line_dash="dot", line_color="#64748b", row=3, col=1)

            fig.update_layout(
                height=720, xaxis_rangeslider_visible=False, template="plotly_dark",
                paper_bgcolor="rgba(13,11,46,0.4)", plot_bgcolor="rgba(13,11,46,0.4)",
                margin=dict(l=10, r=10, t=40, b=10),
                legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1)
            )
            st.plotly_chart(fig, use_container_width=True)

    # ---------------- MAIN LIST / CARD VIEW ----------------
    else:
        if st.button("🚀 Start Full NSE Scan", type="primary", use_container_width=True):
            run_technical_scan()

        if st.session_state.scan_df is not None:
            df_all = st.session_state.scan_df

            df_f = df_all[
                (df_all["pct_below_52w"] <= near_52w_pct) &
                (df_all["Daily Vol"] >= min_daily_vol) &
                (df_all["RS (100)"] >= min_rs_rating)
            ]
            if setup_tab == "Just Broke Out":
                df_f = df_f[df_f["is_fresh_bo"]]
            elif setup_tab == "Basing (Near High)":
                df_f = df_f[~df_f["is_fresh_bo"]]

            if only_stage2:
                df_f = df_f[df_f["is_stage2"]]
            if only_above_21ema:
                df_f = df_f[df_f["above_21"]]
            if only_pocket_pivot:
                df_f = df_f[df_f["is_pocket_pivot"]]

            df_f = df_f.sort_values(by=["RS (100)", "Daily Vol"], ascending=[False, False]).reset_index(drop=True)

            m1, m2, m3, m4 = st.columns(4)
        
                        m1.metric("Scanned", st.session_state.total_scanned)
            m2.metric("Passed", len(df_f))
            m3.metric("Breakouts", int(df_f["is_fresh_bo"].sum()) if not df_f.empty else 0)
            m4.metric("Pocket Pivots", int(df_f["is_pocket_pivot"].sum()) if not df_f.empty else 0)

            if not df_f.empty:
                with st.expander("📋 Copy Tickers for TradingView"):
                    tickers_str = ", ".join([f"NSE:{s}" for s in df_f["Symbol"].tolist()])
                    st.code(tickers_str, language="text")

                view_style = st.radio("View", ["📱 Card View (Mobile)", "📊 Table View"], horizontal=True)

                if view_style == "📱 Card View (Mobile)":
                    for _, r in df_f.head(40).iterrows():
                        badges = ""
                        if r["is_fresh_bo"]:
                            badges += '<span class="badge badge-bo">🔥 52W Breakout</span>'
                        if r["is_pocket_pivot"]:
                            badges += '<span class="badge badge-pp">⚡ Pocket Pivot</span>'
                        if r["is_stage2"]:
                            badges += '<span class="badge badge-s2">Stage 2</span>'
                        if r["above_21"]:
                            badges += '<span class="badge badge-ema">Above 21 EMA</span>'

                        c_color = "#6ee7b7" if r["1D (%)"] >= 0 else "#fda4af"
                        st.markdown(f"""
                        <div class="stock-card">
                            <div style="display:flex; justify-content:space-between; align-items:center;">
                                <span style="font-size:18px; font-weight:700; color:#fff;">{r['Symbol']}</span>
                                <span class="rs-box">RS {r['RS (100)']} ({r['RS Δ']:+d})</span>
                            </div>
                            <div>{badges}</div>
                            <div style="display:flex; justify-content:space-between; margin-top:10px; font-size:13px; color:#e2e8f0;">
                                <span>Price: <b>₹{r['Price (₹)']}</b> (<span style="color:{c_color};">{r['1D (%)']:+}%</span>)</span>
                                <span>Vol: <b>{r['Daily Vol']}x</b></span>
                                <span>52W: <b>-{r['pct_below_52w']}%</b></span>
                            </div>
                        </div>
                        """, unsafe_allow_html=True)
                        if st.button(f"📊 Open {r['Symbol']} Chart", key=f"btn_{r['Symbol']}", use_container_width=True):
                            st.session_state.selected_stock = r["Symbol"]
                            st.rerun()
                else:
                    show_cols = [
                        "Symbol", "Price (₹)", "1D (%)", "RS (100)", "RS Δ",
                        "Daily Vol", "1M (%)", "From 50MA (%)", "ATR (%)", "MA (21/50/200)"
                    ]
                    event = st.dataframe(
                        df_f[show_cols],
                        use_container_width=True,
                        hide_index=True,
                        on_select="rerun",
                        selection_mode="single-row",
                        key="pro_table"
                    )
                    if event and event.selection and event.selection.rows:
                        idx = event.selection.rows[0]
                        st.session_state.selected_stock = df_f.iloc[idx]["Symbol"]
                        st.rerun()

                csv = df_f.to_csv(index=False).encode("utf-8")
                st.download_button("⬇️ Download CSV", csv, "technofunda_pro_scan.csv", "text/csv", use_container_width=True)
            else:
                st.warning("Abhi ke filters par koi stock match nahi hua. Sidebar se filters thode loose karein.")

