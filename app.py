import io
import json
import os
import requests
import yfinance as yf
import pandas as pd
import numpy as np
import streamlit as st
import plotly.graph_objects as go
from plotly.subplots import make_subplots

st.set_page_config(page_title="TECHNO SCANNER", page_icon="📈", layout="wide")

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
    .sm-card {
        background: #ffffff;
        color: #111827;
        border-radius: 14px;
        padding: 14px 16px;
        margin-bottom: 10px;
        box-shadow: 0 6px 20px rgba(0, 0, 0, 0.28);
    }
    .sm-pill {
        display: inline-block;
        padding: 3px 9px;
        border-radius: 6px;
        font-size: 11.5px;
        font-weight: 700;
        margin-right: 6px;
        margin-top: 6px;
    }
    h1, h2, h3, label, p, .stCaption { color: #f4f3ff !important; }
    div[data-testid="stMetric"] {
        background: rgba(20, 17, 54, 0.82);
        border: 1px solid rgba(56, 189, 248, 0.35);
        border-radius: 12px;
        padding: 10px 14px;
    }
    div[data-testid="stMetricValue"] { color: #ffffff !important; }
    div[data-testid="stMetricLabel"] { color: #cbd5e1 !important; }
</style>
""", unsafe_allow_html=True)

if os.path.exists("logo.png"):
    h_col1, h_col2 = st.columns([1, 6])
    with h_col1:
        st.image("logo.png", width=70)
    with h_col2:
        st.markdown("<h1 style='margin:0; color:#38bdf8; letter-spacing:1.5px;'>TECHNO SCANNER</h1>", unsafe_allow_html=True)
        st.caption("All-NSE Technical Breakout • Pro Candlestick Charts • Sector Strength")
else:
    st.markdown("""
    <div style="display:flex; align-items:center; gap:14px; margin-bottom:8px;">
        <svg width="52" height="52" viewBox="0 0 100 100" xmlns="http://www.w3.org/2000/svg">
            <circle cx="50" cy="50" r="44" fill="none" stroke="#38bdf8" stroke-width="5"/>
            <rect x="28" y="54" width="11" height="22" rx="2" fill="#22c55e"/>
            <rect x="44" y="42" width="11" height="34" rx="2" fill="#22c55e"/>
            <rect x="60" y="30" width="11" height="46" rx="2" fill="#22c55e"/>
            <path d="M26 44 L62 20 M62 20 L50 20 M62 20 L62 32" fill="none" stroke="#3b82f6" stroke-width="6" stroke-linecap="round" stroke-linejoin="round"/>
        </svg>
        <div>
            <h1 style="margin:0; font-size:26px; color:#38bdf8; letter-spacing:1.5px;">TECHNO SCANNER</h1>
            <p style="margin:0; font-size:12.5px; color:#cbd5e1;">All-NSE Technical Breakout • Pro Candlestick Charts • Sector Strength</p>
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

@st.cache_data(ttl=86400)
def get_nse_master():
    url = "https://nsearchives.nseindia.com/content/equities/EQUITY_L.csv"
    headers = {"User-Agent": "Mozilla/5.0"}
    try:
        r = requests.get(url, headers=headers, timeout=20)
        r.raise_for_status()
        df = pd.read_csv(io.StringIO(r.text))
        df["SYMBOL"] = df["SYMBOL"].astype(str).str.strip()
        df["NAME OF COMPANY"] = df["NAME OF COMPANY"].astype(str).str.strip()
        df["LABEL"] = df["SYMBOL"] + " — " + df["NAME OF COMPANY"]
        return df[["SYMBOL", "NAME OF COMPANY", "LABEL"]]
    except Exception:
        return pd.DataFrame(columns=["SYMBOL", "NAME OF COMPANY", "LABEL"])

def compute_rsi(series, period=14):
    delta = series.diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    avg_gain = gain.ewm(alpha=1 / period, min_periods=period, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1 / period, min_periods=period, adjust=False).mean()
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

DEFAULTS = {
    "selected_stock": None,
    "show_filters": False,
    "setup_tab": "All Passed",
    "near_52w_pct": 25.0,
    "min_daily_vol": 1.0,
    "min_rs_rating": 60,
    "min_1d_chg": -10.0,
    "min_1m_ret": -20.0,
    "from_50ma_range": (-10.0, 35.0),
    "only_stage2": False,
    "only_above_21ema": False,
    "only_ema_stack": False,
    "only_above_all_ma": False,
    "only_pocket_pivot": False,
    "only_darvas": False,
    "only_fractal": False,
    "only_dpivot": False,
    "only_ema_cross": False,
    "only_d_rsi_ma": False,
    "min_gap_pct": -10.0,
    "d_rsi_range": (0.0, 100.0),
    "w_rsi_range": (0.0, 100.0),
}
for k, v in DEFAULTS.items():
    if k not in st.session_state:
        st.session_state[k] = v

def reset_filters():
    for k, v in DEFAULTS.items():
        if k not in ("selected_stock", "show_filters"):
            st.session_state[k] = v

nse_master = get_nse_master()
search_options = nse_master["LABEL"].tolist() if not nse_master.empty else []

s_col1, s_col2 = st.columns([4.5, 1])
with s_col1:
    picked_label = st.selectbox(
        "Search Stock",
        options=search_options,
        index=None,
        placeholder="🔎 Type ticker or company name (e.g. APOLLO, RELIANCE, TATA)...",
        label_visibility="collapsed"
    )
with s_col2:
    if st.button("Open Chart", type="primary", use_container_width=True):
        if picked_label:
            st.session_state.selected_stock = picked_label.split(" — ")[0].strip()
            st.rerun()

if picked_label and st.session_state.selected_stock != picked_label.split(" — ")[0].strip():
    st.session_state.selected_stock = picked_label.split(" — ")[0].strip()
    st.rerun()

top_c1, top_c2 = st.columns([3, 1.3])
with top_c1:
    main_mode = st.radio("Mode", ["📈 Stocks", "🧭 Sectors"], horizontal=True, label_visibility="collapsed")
with top_c2:
    if main_mode == "📈 Stocks" and not st.session_state.selected_stock:
        btn_label = "✖️ Hide Filters" if st.session_state.show_filters else "⚙️ Filters"
        if st.button(btn_label, use_container_width=True):
            st.session_state.show_filters = not st.session_state.show_filters
            st.rerun()

def render_stock_detail(sym, scan_df=None):
    if st.button("⬅️ Back to Scanner"):
        st.session_state.selected_stock = None
        st.rerun()

    company_name = sym
    if not nse_master.empty and sym in nse_master["SYMBOL"].values:
        company_name = nse_master[nse_master["SYMBOL"] == sym].iloc[0]["NAME OF COMPANY"]

    with st.spinner(f"{sym} chart load ho raha hai..."):
        daily_df = fetch_pro_chart_data(sym, interval="1d")
        weekly_df = fetch_pro_chart_data(sym, interval="1wk")

    if daily_df.empty:
        st.error(f"**{sym}** ke liye NSE data nahi mila.")
        return

    d_last = daily_df.iloc[-1]
    d_prev = daily_df.iloc[-2] if len(daily_df) > 1 else d_last
    cmp = float(d_last["Close"])
    chg_1d = ((cmp - float(d_prev["Close"])) / float(d_prev["Close"])) * 100 if float(d_prev["Close"]) > 0 else 0.0
    high_52w = float(daily_df["High"].tail(252).max())
    from_52w = ((cmp - high_52w) / high_52w) * 100 if high_52w > 0 else 0.0

    d_rsi = float(d_last["RSI"]) if not pd.isna(d_last["RSI"]) else 0.0
    w_rsi = float(weekly_df.iloc[-1]["RSI"]) if (not weekly_df.empty and not pd.isna(weekly_df.iloc[-1]["RSI"])) else 0.0
    chg_color = "#15803d" if chg_1d >= 0 else "#dc2626"

    st.markdown(f"""
    <div class="sm-card">
        <div style="display:flex; align-items:baseline; gap:10px; flex-wrap:wrap;">
            <span style="font-size:24px; font-weight:800; color:#111827;">{sym}</span>
            <span style="font-size:21px; font-weight:700; color:#111827;">₹{cmp:,.2f}</span>
            <span style="font-size:15px; font-weight:700; color:{chg_color};">{chg_1d:+.2f}%</span>
        </div>
        <div style="font-size:13px; color:#6b7280; margin-top:2px;">{company_name}</div>
        <div style="margin-top:6px;">
            <span class="sm-pill" style="background:#fef3c7; color:#b45309;">1D: {chg_1d:+.1f}%</span>
            <span class="sm-pill" style="background:#dcfce7; color:#15803d;">D: RSI {d_rsi:.1f}</span>
            <span class="sm-pill" style="background:#e0f2fe; color:#0369a1;">W: RSI {w_rsi:.1f}</span>
            <span class="sm-pill" style="background:#f3f4f6; color:#374151;">52W High: {from_52w:.1f}%</span>
        </div>
    </div>
    """, unsafe_allow_html=True)

    c_tf1, c_tf2 = st.columns([1.2, 2])
    with c_tf1:
        tf_mode = st.radio("Interval", ["Daily", "Weekly"], horizontal=True, label_visibility="collapsed")
    with c_tf2:
        range_pick = st.radio("Range", ["3M", "6M", "12M", "2Y"], index=1, horizontal=True, label_visibility="collapsed")

    ma_c1, ma_c2, ma_c3, ma_c4 = st.columns(4)
    show_10 = ma_c1.checkbox("10", value=True)
    show_20 = ma_c2.checkbox("20", value=True)
    show_50 = ma_c3.checkbox("50", value=True)
    show_200 = ma_c4.checkbox("200", value=True)

    full_df = daily_df if tf_mode == "Daily" else weekly_df
    bars_map = {"3M": 65, "6M": 130, "12M": 252, "2Y": 504} if tf_mode == "Daily" else {"3M": 13, "6M": 26, "12M": 52, "2Y": 104}
    chart_df = full_df.tail(bars_map[range_pick])

    fig = make_subplots(rows=2, cols=1, shared_xaxes=True, vertical_spacing=0.05, row_heights=[0.74, 0.26])
    fig.add_trace(go.Candlestick(
        x=chart_df.index,
        open=chart_df["Open"],
        high=chart_df["High"],
        low=chart_df["Low"],
        close=chart_df["Close"],
        increasing_line_color="#16a34a",
        increasing_fillcolor="#16a34a",
        decreasing_line_color="#dc2626",
        decreasing_fillcolor="#dc2626",
        name=sym
    ), row=1, col=1)

    if show_10:
        fig.add_trace(go.Scatter(x=chart_df.index, y=chart_df["MA10"], name="10 MA", line=dict(color="#0d9488", width=1.4)), row=1, col=1)
    if show_20:
        fig.add_trace(go.Scatter(x=chart_df.index, y=chart_df["MA20"], name="20 EMA", line=dict(color="#f59e0b", width=1.5)), row=1, col=1)
    if show_50:
        fig.add_trace(go.Scatter(x=chart_df.index, y=chart_df["MA50"], name="50 SMA", line=dict(color="#3b82f6", width=1.6)), row=1, col=1)
    if show_200:
        fig.add_trace(go.Scatter(x=chart_df.index, y=chart_df["MA200"], name="200 SMA", line=dict(color="#9333ea", width=1.7)), row=1, col=1)

    fig.add_hline(y=cmp, line_dash="dash", line_color="#16a34a", line_width=1, row=1, col=1)

    fig.add_trace(go.Scatter(x=chart_df.index, y=chart_df["RSI"], name="RSI 14", line=dict(color="#2563eb", width=1.5)), row=2, col=1)
    fig.add_trace(go.Scatter(x=chart_df.index, y=chart_df["RSI_MA"], name="RSI 14 MA", line=dict(color="#f59e0b", width=1.4)), row=2, col=1)
    fig.add_hline(y=70, line_dash="dot", line_color="#cbd5e1", line_width=1, row=2, col=1)
    fig.add_hline(y=50, line_dash="dash", line_color="#334155", line_width=1, row=2, col=1)
    fig.add_hline(y=30, line_dash="dot", line_color="#cbd5e1", line_width=1, row=2, col=1)

    fig.update_layout(
        height=640,
        dragmode="pan",
        hovermode="x unified",
        xaxis_rangeslider_visible=False,
        template="plotly_white",
        paper_bgcolor="#ffffff",
        plot_bgcolor="#ffffff",
        margin=dict(l=8, r=55, t=20, b=10),
        legend=dict(orientation="h", yanchor="bottom", y=1.01, xanchor="left", x=0, font=dict(size=11)),
        yaxis=dict(side="right", gridcolor="#f1f5f9"),
        yaxis2=dict(side="right", range=[0, 100], gridcolor="#f1f5f9"),
        xaxis=dict(gridcolor="#f8fafc"),
        xaxis2=dict(gridcolor="#f8fafc"),
    )

    st.plotly_chart(
        fig,
        use_container_width=True,
        config={"scrollZoom": True, "displaylogo": False, "modeBarButtonsToRemove": ["select2d", "lasso2d"]}
    )
    st.caption(f"💡 Chart par **drag karke move** aur **pinch/scroll karke zoom** kar sakte hain • [Open in TradingView ↗](https://www.tradingview.com/chart/?symbol=NSE%3A{sym})")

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
    if not data_payload:
        st.info("⏳ `latest_scan.json` abhi repo mein generate nahi hui hai. GitHub Actions mein `daily_scan.yml` ko **Run workflow** karein!")
        st.stop()

    total_scanned = data_payload.get("total_scanned", len(df_scan_all))
    updated_at = data_payload.get("updated_at", "Latest")

    if st.session_state.show_filters:
        with st.container(border=True):
            f_hdr1, f_hdr2 = st.columns([3, 1])
            with f_hdr1:
                st.subheader("🎛️ Custom Filters — Build your own setup")
            with f_hdr2:
                if st.button("🔄 Reset filters", use_container_width=True):
                    reset_filters()
                    st.rerun()

            st.markdown("**Setups & Signals**")
            fc1, fc2, fc3 = st.columns(3)
            with fc1:
                st.session_state.setup_tab = st.radio(
                    "Setup Focus",
                    ["All Passed", "Just Broke Out", "Basing (Near High)"],
                    index=["All Passed", "Just Broke Out", "Basing (Near High)"].index(st.session_state.setup_tab)
                )
            with fc2:
                st.session_state.only_stage2 = st.checkbox("Stage 2 (Trend)", value=st.session_state.only_stage2)
                st.session_state.only_pocket_pivot = st.checkbox("Pocket Pivot", value=st.session_state.only_pocket_pivot)
            with fc3:
                st.session_state.only_above_21ema = st.checkbox("Above 21 EMA", value=st.session_state.only_above_21ema)
                st.session_state.only_ema_stack = st.checkbox("EMA Stack (Price>21>50>200)", value=st.session_state.only_ema_stack)
                st.session_state.only_above_all_ma = st.checkbox("Above All MAs (21, 50, 200)", value=st.session_state.only_above_all_ma)

            st.markdown("**Pro Signals & Momentum**")
            pc1, pc2, pc3 = st.columns(3)
            with pc1:
                st.session_state.only_darvas = st.checkbox("Darvas Box BO", value=st.session_state.only_darvas)
                st.session_state.only_fractal = st.checkbox("Fractal Breakout", value=st.session_state.only_fractal)
            with pc2:
                st.session_state.only_dpivot = st.checkbox("Crossed D-Pivot", value=st.session_state.only_dpivot)
                st.session_state.only_ema_cross = st.checkbox("10/20 EMA Cross", value=st.session_state.only_ema_cross)
            with pc3:
                st.session_state.only_d_rsi_ma = st.checkbox("Daily RSI > MA", value=st.session_state.only_d_rsi_ma)
                st.session_state.min_gap_pct = st.slider("Min Gap Up (%)", -10.0, 10.0, float(st.session_state.min_gap_pct), 0.5)

            rs1, rs2 = st.columns(2)
            with rs1:
                st.session_state.d_rsi_range = st.slider("Daily RSI Range", 0.0, 100.0, tuple(st.session_state.d_rsi_range), 1.0)
            with rs2:
                st.session_state.w_rsi_range = st.slider("Weekly RSI Range", 0.0, 100.0, tuple(st.session_state.w_rsi_range), 1.0)

            st.markdown("**Trend, Volume & Return**")
            sl1, sl2 = st.columns(2)
            with sl1:
                st.session_state.near_52w_pct = st.slider("Near 52-week high (Within %)", 1.0, 35.0, float(st.session_state.near_52w_pct), 0.5)
                st.session_state.min_daily_vol = st.slider("Volume Expansion (Daily vs 20D Avg)", 0.5, 5.0, float(st.session_state.min_daily_vol), 0.1)
                st.session_state.min_rs_rating = st.slider("Min RS Rating (1–100)", 1, 100, int(st.session_state.min_rs_rating), 1)
            with sl2:
                st.session_state.min_1d_chg = st.slider("Min 1D Change (%)", -10.0, 15.0, float(st.session_state.min_1d_chg), 0.5)
                st.session_state.min_1m_ret = st.slider("Min 1M Return (%)", -20.0, 50.0, float(st.session_state.min_1m_ret), 1.0)
                st.session_state.from_50ma_range = st.slider("% From 50MA Range", -15.0, 50.0, tuple(st.session_state.from_50ma_range), 1.0)

            if st.button("✅ Show matches", type="primary", use_container_width=True):
                st.session_state.show_filters = False
                st.rerun()

    st.caption(f"🟢 Last Auto-Scan: **{updated_at}**")

    lo_50, hi_50 = st.session_state.from_50ma_range
    df_f = df_scan_all[
        (df_scan_all["pct_below_52w"] <= st.session_state.near_52w_pct) &
        (df_scan_all["Daily Vol"] >= st.session_state.min_daily_vol) &
        (df_scan_all["RS (100)"] >= st.session_state.min_rs_rating) &
        (df_scan_all["1D (%)"] >= st.session_state.min_1d_chg) &
        (df_scan_all["1M (%)"] >= st.session_state.min_1m_ret) &
        (df_scan_all["From 50MA (%)"] >= lo_50) &
        (df_scan_all["From 50MA (%)"] <= hi_50)
    ]
    if st.session_state.setup_tab == "Just Broke Out":
        df_f = df_f[df_f["is_fresh_bo"]]
    elif st.session_state.setup_tab == "Basing (Near High)":
        df_f = df_f[~df_f["is_fresh_bo"]]
    if st.session_state.only_stage2:
        df_f = df_f[df_f["is_stage2"]]
    if st.session_state.only_above_21ema:
        df_f = df_f[df_f["above_21"]]
    if st.session_state.only_pocket_pivot:
        df_f = df_f[df_f["is_pocket_pivot"]]
    if st.session_state.only_ema_stack:
        df_f = df_f[(df_f["Price (₹)"] > df_f["EMA21"]) & (df_f["EMA21"] > df_f["MA50"]) & (df_f["MA50"] > df_f["MA200"])]
    if st.session_state.only_above_all_ma:
        df_f = df_f[(df_f["Price (₹)"] > df_f["EMA21"]) & (df_f["Price (₹)"] > df_f["MA50"]) & (df_f["Price (₹)"] > df_f["MA200"])]

    if "is_darvas_bo" in df_f.columns and st.session_state.only_darvas:
        df_f = df_f[df_f["is_darvas_bo"]]
    if "is_fractal_bo" in df_f.columns and st.session_state.only_fractal:
        df_f = df_f[df_f["is_fractal_bo"]]
    if "is_dpivot_cross" in df_f.columns and st.session_state.only_dpivot:
        df_f = df_f[df_f["is_dpivot_cross"]]
    if "is_ema_cross_10_20" in df_f.columns and st.session_state.only_ema_cross:
        df_f = df_f[df_f["is_ema_cross_10_20"]]
    if "d_rsi_above_ma" in df_f.columns and st.session_state.only_d_rsi_ma:
        df_f = df_f[df_f["d_rsi_above_ma"]]
    if "Gap (%)" in df_f.columns:
        df_f = df_f[df_f["Gap (%)"] >= st.session_state.min_gap_pct]
    if "d_rsi" in df_f.columns:
        d_lo, d_hi = st.session_state.d_rsi_range
        df_f = df_f[(df_f["d_rsi"] >= d_lo) & (df_f["d_rsi"] <= d_hi)]
    if "w_rsi" in df_f.columns:
        w_lo, w_hi = st.session_state.w_rsi_range
        df_f = df_f[(df_f["w_rsi"] >= w_lo) & (df_f["w_rsi"] <= w_hi)]

    df_f = df_f.sort_values(by=["RS (100)", "Daily Vol"], ascending=[False, False]).reset_index(drop=True)

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Scanned", total_scanned)
    m2.metric("Matches", len(df_f))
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
            show_cols = ["Symbol", "Price (₹)", "1D (%)", "RS (100)", "RS Δ", "Daily Vol", "1M (%)", "From 50MA (%)", "ATR (%)", "MA (21/50/200)"]
            event = st.dataframe(df_f[show_cols], use_container_width=True, hide_index=True, on_select="rerun", selection_mode="single-row", key="pro_table")
            if event and event.selection and event.selection.rows:
                idx = event.selection.rows[0]
                st.session_state.selected_stock = df_f.iloc[idx]["Symbol"]
                st.rerun()

        csv = df_f.to_csv(index=False).encode("utf-8")
        st.download_button("⬇️ Download CSV", csv, "technofunda_pro_scan.csv", "text/csv", use_container_width=True)
    else:
        st.warning("Abhi ke filters par koi stock match nahi hua. Upar **⚙️ Filters** button dabakar filters thode loose karein.")
        
