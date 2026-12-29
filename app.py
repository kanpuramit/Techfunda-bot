import json
import os
import yfinance as yf
import pandas as pd
import numpy as np
import streamlit as st
import plotly.graph_objects as go
from plotly.subplots import make_subplots

st.set_page_config(page_title="TECHNO SCANNER", page_icon="📈", layout="wide")

# PURPLE / RED / BLUE THEME + WHITE TEXT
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
        border-radius: 10px;
        font-weight: 700;
    }
    .stock-card {
        background: linear-gradient(145deg, rgba(23, 20, 62, 0.92), rgba(52, 16, 48, 0.85));
        border: 1px solid rgba(139, 92, 246, 0.45);
        border-radius: 14px;
        padding: 14px 16px;
        margin-bottom: 10px;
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
    h1, h2, h3, label, p, .stCaption {
        color: #f4f3ff !important;
    }
    div[data-testid="stMetric"] {
        background: rgba(20, 17, 54, 0.82);
        border: 1px solid rgba(56, 189, 248, 0.35);
        border-radius: 12px;
        padding: 10px 14px;
    }
    div[data-testid="stMetricValue"] {
        color: #ffffff !important;
    }
    div[data-testid="stMetricLabel"] {
        color: #cbd5e1 !important;
    }
</style>
""", unsafe_allow_html=True)

# BRAND HEADER (TECHNO SCANNER + LOGO)
if os.path.exists("logo.png"):
    h_col1, h_col2 = st.columns([1, 6])
    with h_col1:
        st.image("logo.png", width=72)
    with h_col2:
        st.markdown("<h1 style='margin:0; color:#38bdf8; letter-spacing:1.5px;'>TECHNO SCANNER</h1>", unsafe_allow_html=True)
        st.caption("All-NSE Technical Breakout • Candlestick Charts • RS • Sector Strength")
else:
    st.markdown("""
    <div style="display:flex; align-items:center; gap:14px; margin-bottom:8px;">
        <svg width="54" height="54" viewBox="0 0 100 100" xmlns="http://www.w3.org/2000/svg">
            <circle cx="50" cy="50" r="44" fill="none" stroke="#38bdf8" stroke-width="5"/>
            <rect x="28" y="54" width="11" height="22" rx="2" fill="#22c55e"/>
            <rect x="44" y="42" width="11" height="34" rx="2" fill="#22c55e"/>
            <rect x="60" y="30" width="11" height="46" rx="2" fill="#22c55e"/>
            <path d="M26 44 L62 20 M62 20 L50 20 M62 20 L62 32" fill="none" stroke="#3b82f6" stroke-width="6" stroke-linecap="round" stroke-linejoin="round"/>
        </svg>
        <div>
            <h1 style="margin:0; font-size:28px; color:#38bdf8; letter-spacing:1.5px;">TECHNO SCANNER</h1>
            <p style="margin:0; font-size:13px; color:#cbd5e1;">All-NSE Technical Breakout • Pro Candlestick Charts • Sector Strength</p>
        </div>
    </div>
    """, unsafe_allow_html=True)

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

@st.cache_data(ttl=900)
def fetch_pro_chart_data(symbol, interval="1d"):
    period = "2y" if interval == "1d" else "5y"
    df = yf.Ticker(f"{symbol}.NS").history(period=period, interval=interval).dropna()
    if df.empty:
        return df
    df["MA10"] = df["Close"].rolling(10).mean()
    df["MA20"] = df["Close"].ewm(span=20, adjust=False).mean()
    df["MA50"] = df["Close"].rolling(50).mean()
    df["MA200"] = df["Close"].rolling(200).mean()
    df["VOL_MA20"] = df["Volume"].rolling(20).mean()
    df["RSI"] = compute_rsi(df["Close"], 14)
    df["RSI_MA"] = df["RSI"].rolling(14).mean()
    return df

@st.cache_data(ttl=300)
def load_latest_scan():
    if os.path.exists("latest_scan.json"):
        with open("latest_scan.json", "r", encoding="utf-8") as f:
            return json.load(f)
    return None

if "selected_stock" not in st.session_state:
    st.session_state.selected_stock = None

# TOP SEARCH BAR (Direct NSE Symbol Search)
s_col1, s_col2 = st.columns([4, 1])
with s_col1:
    search_query = st.text_input(
        "Search Stock",
        placeholder="🔎 Search NSE Code (e.g. RELIANCE, STARHEALTH, APOLLOPIPE, BEML)...",
        label_visibility="collapsed"
    ).strip().upper()
with s_col2:
    if st.button("Search", type="primary", use_container_width=True):
        if search_query:
            clean_sym = search_query.replace(".NS", "").strip()
            st.session_state.selected_stock = clean_sym
            st.rerun()

main_mode = st.radio("Mode", ["📈 Stocks", "🧭 Sectors"], horizontal=True, label_visibility="collapsed")

# =========================================================
# PRO STOCK DETAIL & CANDLESTICK CHART PAGE
# =========================================================
def render_stock_detail(sym, scan_df=None):
    if st.button("⬅️ Back to Scanner"):
        st.session_state.selected_stock = None
        st.rerun()

    # Controls: Daily/Weekly + Timeframe (ScreeningMantis / Market Strength style)
    c_title, c_tf1, c_tf2 = st.columns([1.4, 1.3, 2])
    with c_title:
        st.subheader(f"📊 {sym}")
    with c_tf1:
        tf_mode = st.radio("Interval", ["Daily", "Weekly"], horizontal=True, label_visibility="collapsed")
    with c_tf2:
        range_pick = st.radio("Range", ["3M", "6M", "12M", "2Y"], index=1, horizontal=True, label_visibility="collapsed")

    ma_c1, ma_c2, ma_c3, ma_c4, ma_c5 = st.columns(5)
    show_10 = ma_c1.checkbox("10 MA", value=True)
    show_20 = ma_c2.checkbox("20 EMA", value=True)
    show_50 = ma_c3.checkbox("50 SMA", value=True)
    show_200 = ma_c4.checkbox("200 SMA", value=True)
    show_52w = ma_c5.checkbox("52W H/L", value=True)

    interval = "1d" if tf_mode == "Daily" else "1wk"
    with st.spinner(f"{sym} chart load ho raha hai..."):
        full_df = fetch_pro_chart_data(sym, interval=interval)

    if full_df.empty:
        st.error(f"**{sym}** ke liye NSE data nahi mila. Kripya sahi NSE symbol check karein.")
        return

    lookback_52 = 252 if interval == "1d" else 52
    high_52w = float(full_df["High"].tail(lookback_52).max())
    low_52w = float(full_df["Low"].tail(lookback_52).min())

    bars_map = {"3M": 65, "6M": 130, "12M": 252, "2Y": 504} if interval == "1d" else {"3M": 13, "6M": 26, "12M": 52, "2Y": 104}
    chart_df = full_df.tail(bars_map[range_pick])

    last = full_df.iloc[-1]
    prev = full_df.iloc[-2] if len(full_df) > 1 else last
    cmp = float(last["Close"])
    chg_pct = ((cmp - float(prev["Close"])) / float(prev["Close"])) * 100 if float(prev["Close"]) > 0 else 0.0
    from_high = ((cmp - high_52w) / high_52w) * 100 if high_52w > 0 else 0.0
    rsi_val = float(last["RSI"]) if not pd.isna(last["RSI"]) else 0.0
    rsi_ma_val = float(last["RSI_MA"]) if not pd.isna(last["RSI_MA"]) else 0.0

    # Top OHLC Strip (Market Strength style)
    st.caption(
        f"**O** `{last['Open']:.2f}`  **H** `{last['High']:.2f}`  **L** `{last['Low']:.2f}`  **C** `{cmp:.2f}` (`{chg_pct:+.2f}%`)  "
        f"• **52W H:** `₹{high_52w:.2f}` ({from_high:.1f}%)  • **52W L:** `₹{low_52w:.2f}`  "
        f"• [TradingView ↗](https://www.tradingview.com/chart/?symbol=NSE%3A{sym})"
    )

    fig = make_subplots(
        rows=3, cols=1, shared_xaxes=True, vertical_spacing=0.03,
        row_heights=[0.60, 0.18, 0.22]
    )

    fig.add_trace(go.Candlestick(
        x=chart_df.index,
        open=chart_df["Open"],
        high=chart_df["High"],
        low=chart_df["Low"],
        close=chart_df["Close"],
        increasing_line_color="#22c55e",
        increasing_fillcolor="#22c55e",
        decreasing_line_color="#ef4444",
        decreasing_fillcolor="#ef4444",
        name=sym
    ), row=1, col=1)

    if show_10:
        fig.add_trace(go.Scatter(x=chart_df.index, y=chart_df["MA10"], name="10 MA", line=dict(color="#14b8a6", width=1.2)), row=1, col=1)
    if show_20:
        fig.add_trace(go.Scatter(x=chart_df.index, y=chart_df["MA20"], name="20 EMA", line=dict(color="#f59e0b", width=1.4)), row=1, col=1)
    if show_50:
        fig.add_trace(go.Scatter(x=chart_df.index, y=chart_df["MA50"], name="50 SMA", line=dict(color="#3b82f6", width=1.6)), row=1, col=1)
    if show_200:
        fig.add_trace(go.Scatter(x=chart_df.index, y=chart_df["MA200"], name="200 SMA", line=dict(color="#a855f7", width=1.8)), row=1, col=1)

    if show_52w:
        fig.add_hline(y=high_52w, line_dash="dash", line_color="#38bdf8", line_width=1, annotation_text=f"52W H ₹{high_52w:.1f}", annotation_position="top left", row=1, col=1)
        fig.add_hline(y=low_52w, line_dash="dot", line_color="#f43f5e", line_width=1, annotation_text=f"52W L ₹{low_52w:.1f}", annotation_position="bottom left", row=1, col=1)

    # Current Price dashed line
    fig.add_hline(y=cmp, line_dash="dot", line_color="#22c55e", line_width=1, row=1, col=1)

    vol_colors = ["rgba(34,197,94,0.85)" if c >= o else "rgba(239,68,68,0.85)" for c, o in zip(chart_df["Close"], chart_df["Open"])]
    fig.add_trace(go.Bar(x=chart_df.index, y=chart_df["Volume"], name="Volume", marker_color=vol_colors), row=2, col=1)
    fig.add_trace(go.Scatter(x=chart_df.index, y=chart_df["VOL_MA20"], name="Vol MA20", line=dict(color="#fbbf24", width=1.2)), row=2, col=1)

    fig.add_trace(go.Scatter(x=chart_df.index, y=chart_df["RSI"], name="RSI(14)", line=dict(color="#38bdf8", width=1.5)), row=3, col=1)
    fig.add_trace(go.Scatter(x=chart_df.index, y=chart_df["RSI_MA"], name="RSI MA(14)", line=dict(color="#f59e0b", width=1.4)), row=3, col=1)
    fig.add_hline(y=70, line_dash="dash", line_color="#f43f5e", line_width=1, row=3, col=1)
    fig.add_hline(y=30, line_dash="dash", line_color="#22c55e", line_width=1, row=3, col=1)
    fig.add_hline(y=50, line_dash="dot", line_color="#64748b", line_width=1, row=3, col=1)

    # NO ACCIDENTAL ZOOM + RIGHT-SIDE PRICE SCALE (TradingView / ScreeningMantis feel)
    fig.update_layout(
        height=700,
        dragmode=False,
        hovermode="x unified",
        xaxis_rangeslider_visible=False,
        template="plotly_dark",
        paper_bgcolor="rgba(10, 10, 28, 0.90)",
        plot_bgcolor="rgba(10, 10, 28, 0.90)",
        margin=dict(l=8, r=55, t=28, b=10),
        legend=dict(orientation="h", yanchor="bottom", y=1.01, xanchor="left", x=0, font=dict(size=11)),
        yaxis=dict(side="right", fixedrange=True, gridcolor="rgba(148,163,184,0.12)"),
        yaxis2=dict(side="right", fixedrange=True, gridcolor="rgba(148,163,184,0.08)"),
        yaxis3=dict(side="right", fixedrange=True, range=[0, 100], gridcolor="rgba(148,163,184,0.10)"),
        xaxis=dict(fixedrange=True, gridcolor="rgba(148,163,184,0.08)"),
        xaxis2=dict(fixedrange=True, gridcolor="rgba(148,163,184,0.08)"),
        xaxis3=dict(fixedrange=True, gridcolor="rgba(148,163,184,0.08)"),
    )

    st.plotly_chart(
        fig,
        use_container_width=True,
        config={"displayModeBar": False, "scrollZoom": False, "doubleClick": False}
    )

    # Bottom Metric Strip (Market Strength style)
    m1, m2, m3, m4, m5 = st.columns(5)
    m1.metric("CMP", f"₹{cmp:.2f}", f"{chg_pct:+.2f}%")
    m2.metric("From 52W High", f"{from_high:.1f}%")
    m3.metric("RSI (14)", f"{rsi_val:.1f}", f"MA {rsi_ma_val:.1f}")
    if scan_df is not None and sym in scan_df["Symbol"].values:
        r_info = scan_df[scan_df["Symbol"] == sym].iloc[0]
        m4.metric("RS (100)", f"{int(r_info['RS (100)'])}", f"Δ {int(r_info['RS Δ']):+d}")
        m5.metric("Stage", "Stage 2" if r_info["is_stage2"] else "Base")
    else:
        ma50_v = float(last["MA50"]) if not pd.isna(last["MA50"]) else 0.0
        ma200_v = float(last["MA200"]) if not pd.isna(last["MA200"]) else 0.0
        m4.metric("50 SMA", f"₹{ma50_v:.1f}")
        m5.metric("200 SMA", f"₹{ma200_v:.1f}")



# =========================================================
# ROUTING
# =========================================================
data_payload = load_latest_scan()
df_scan_all = pd.DataFrame(data_payload["stocks"]) if data_payload else None

if st.session_state.selected_stock:
    render_stock_detail(st.session_state.selected_stock, df_scan_all)

elif main_mode == "🧭 Sectors":
    st.subheader("🧭 NSE Sector Strength Leaderboard")
    if st.button("🔄 Refresh Sectors", type="primary"):
        fetch_sector_analysis.clear()
    with st.spinner("Sector indices analyze ho rahe hain..."):
        sec_df = fetch_sector_analysis()
    if not sec_df.empty:
        c1, c2, c3 = st.columns(3)
        c1.metric("Top Sector", sec_df.iloc[0]["Sector"])
        c2.metric("Best 1M Return", f"{sec_df['1M (%)'].max()}%")
        c3.metric("Strongest 1D", f"{sec_df['1D (%)'].max()}%")
        fig = go.Figure(go.Bar(
            x=sec_df["Sector"],
            y=sec_df["1M (%)"],
            marker=dict(color=sec_df["1M (%)"], colorscale=[[0, "#e11d48"], [0.5, "#7c3aed"], [1, "#3b82f6"]]),
            text=[f"{v}%" for v in sec_df["1M (%)"]],
            textposition="outside"
        ))
        fig.update_layout(
            title="Sector 1-Month Performance (%)",
            template="plotly_dark",
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            height=380
        )
        st.plotly_chart(fig, use_container_width=True)
        st.dataframe(sec_df, use_container_width=True, hide_index=True)
    else:
        st.warning("Sector data abhi fetch nahi ho paya.")

else:
    if not data_payload:
        st.info("⏳ `latest_scan.json` abhi repo mein generate nahi hui hai. GitHub Actions mein `daily_scan.yml` ko **Run workflow** karein — uske baad app kholte hi saare stocks turant dikhenge! (Tab tak aap upar **Search** bar se koi bhi stock search karke chart dekh sakte hain.)")
        st.stop()

    total_scanned = data_payload.get("total_scanned", len(df_scan_all))
    updated_at = data_payload.get("updated_at", "Latest")

    st.sidebar.header("⚙️ Pro Filters")
    setup_tab = st.sidebar.radio("Setup Focus", ["All Passed", "Just Broke Out", "Basing (Near High)"])
    near_52w_pct = st.sidebar.slider("52W High ke andar (%)", 1.0, 35.0, 20.0, 0.5)
    min_daily_vol = st.sidebar.slider("Min Daily Vol Ratio (20D)", 0.5, 5.0, 1.0, 0.1)
    min_rs_rating = st.sidebar.slider("Min RS Rating (1–100)", 1, 100, 65, 1)
    only_stage2 = st.sidebar.checkbox("Only Stage 2 (Trend)", value=False)
    only_above_21ema = st.sidebar.checkbox("Only Above 21 EMA", value=False)
    only_pocket_pivot = st.sidebar.checkbox("Only Pocket Pivot", value=False)

    if st.sidebar.button("🔄 Reload Latest Data"):
        load_latest_scan.clear()
        st.rerun()

    st.caption(f"🟢 Last Auto-Scan: **{updated_at}**")

    df_f = df_scan_all[
        (df_scan_all["pct_below_52w"] <= near_52w_pct) &
        (df_scan_all["Daily Vol"] >= min_daily_vol) &
        (df_scan_all["RS (100)"] >= min_rs_rating)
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
    m1.metric("Scanned", total_scanned)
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
                        <span class="rs-box">RS {int(r['RS (100)'])} ({int(r['RS Δ']):+d})</span>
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
            
