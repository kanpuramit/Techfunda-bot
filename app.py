import io
import json
import os
from datetime import datetime, timedelta, timezone

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import requests
import streamlit as st
import yfinance as yf
from plotly.subplots import make_subplots

st.set_page_config(page_title="TECHNO SCANNER", page_icon="📈", layout="wide")

st.markdown("""
<style>
.stApp {background:#f6f8fb; color:#0f172a;}
header[data-testid="stHeader"] {background:#f6f8fb;}
h1,h2,h3,label,p,.stCaption,div[data-testid="stMetricValue"],div[data-testid="stMetricLabel"] {color:#0f172a !important;}
.stButton > button, .stDownloadButton > button {background:#fff; color:#0f172a; border:1px solid #cbd5e1; border-radius:8px;}
.stButton > button[kind="primary"] {background:#0f766e; border-color:#0f766e;}
.stButton > button[kind="primary"] p {color:#fff !important;}
div[data-baseweb="select"] > div {background:#fff; color:#0f172a;}
.stock-card, .sm-card, div[data-testid="stMetric"] {background:#fff; color:#0f172a; border:1px solid #e2e8f0; border-radius:10px; padding:10px 14px; margin-bottom:8px;}
.badge {display:inline-block; padding:1px 8px; border-radius:6px; font-size:11px; font-weight:600; margin:4px 6px 0 0;}
.badge-bo {background:#ffe4e6; color:#be123c;}
.badge-pp {background:#dbeafe; color:#1d4ed8;}
.badge-s2 {background:#f3e8ff; color:#7e22ce;}
.badge-ema {background:#dcfce7; color:#15803d;}
.rs-box {background:#0f766e; color:#fff; padding:2px 10px; border-radius:6px; font-weight:700; font-size:13px;}
</style>
""", unsafe_allow_html=True)

if os.path.exists("logo.png"):
    logo_col, title_col = st.columns([1, 6])
    logo_col.image("logo.png", width=70)
    title_col.title("TECHNO SCANNER")
else:
    st.title("📈 TECHNO SCANNER")
st.caption("All-NSE Technical Breakout • Pro Candlestick Charts • Sector Strength")

SECTOR_INDICES = {
    "Nifty Bank": "^NSEBANK", "Nifty IT": "^CNXIT", "Nifty Pharma": "^CNXPHARMA",
    "Nifty Auto": "^CNXAUTO", "Nifty Metal": "^CNXMETAL", "Nifty Energy": "^CNXENERGY",
    "Nifty FMCG": "^CNXFMCG", "Nifty Realty": "^CNXREALTY",
    "Nifty PSU Bank": "^CNXPSUBANK", "Nifty Media": "^CNXMEDIA",
}

# key: (default)
DEFAULTS = {
    "setup_tab": "All Passed", "near_52w_pct": 25.0, "min_daily_vol": 1.0, "min_turnover": 5.0,
    "min_rs_rating": 60, "min_1d_chg": -10.0, "min_1m_ret": -20.0,
    "from_50ma_range": (-10.0, 35.0), "min_gap_pct": -10.0,
    "d_rsi_range": (0.0, 100.0), "w_rsi_range": (0.0, 100.0),
}
FLAGS = {
    "only_stage2": ("Stage 2 (Trend)", "is_stage2"),
    "only_pocket_pivot": ("Pocket Pivot", "is_pocket_pivot"),
    "only_above_21ema": ("Above 21 EMA", "above_21"),
    "only_darvas": ("Darvas Box BO", "is_darvas_bo"),
    "only_fractal": ("Fractal Breakout", "is_fractal_bo"),
    "only_dpivot": ("Crossed D-Pivot", "is_dpivot_cross"),
    "only_ema_cross": ("10/20 EMA Cross", "is_ema_cross_10_20"),
    "only_d_rsi_ma": ("Daily RSI > MA", "d_rsi_above_ma"),
}
MA_FLAGS = {"only_ema_stack": "EMA Stack (Price>21>50>200)", "only_above_all_ma": "Above All MAs"}
DEFAULTS.update({k: False for k in [*FLAGS, *MA_FLAGS]})

for k, v in DEFAULTS.items():
    st.session_state[k] = st.session_state.get(k, v)  # keeps hidden filters alive
st.session_state.setdefault("selected_stock", None)
st.session_state.setdefault("show_filters", False)
st.session_state.setdefault("card_limit", 40)


def reset_filters():
    st.session_state.update(DEFAULTS)


def open_stock(sym):
    st.session_state.selected_stock = sym


def open_from_search():
    label = st.session_state.search_box
    if label:
        open_stock(label.split(" — ")[0].strip())


@st.cache_data(ttl=86400)
def download_nse_master():
    url = "https://nsearchives.nseindia.com/content/equities/EQUITY_L.csv"
    r = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=20)
    r.raise_for_status()
    df = pd.read_csv(io.StringIO(r.text))
    df["SYMBOL"] = df["SYMBOL"].astype(str).str.strip()
    df["LABEL"] = df["SYMBOL"] + " — " + df["NAME OF COMPANY"].astype(str).str.strip()
    return df[["SYMBOL", "NAME OF COMPANY", "LABEL"]]


def get_nse_master():
    try:  # failures are not cached
        return download_nse_master()
    except Exception:
        return pd.DataFrame(columns=["SYMBOL", "NAME OF COMPANY", "LABEL"])


def compute_rsi(series, period=14):
    d = series.diff()
    gain = d.clip(lower=0).ewm(alpha=1 / period, min_periods=period, adjust=False).mean()
    loss = (-d.clip(upper=0)).ewm(alpha=1 / period, min_periods=period, adjust=False).mean()
    return 100 - 100 / (1 + gain / loss)


@st.cache_data(ttl=1800)
def fetch_sector_analysis():
    rows = []
    for name, ticker in SECTOR_INDICES.items():
        try:
            close = yf.Ticker(ticker).history(period="1y")["Close"].dropna()
            if len(close) < 70:
                continue
            cmp = float(close.iloc[-1])
            ret = {n: round((cmp / float(close.iloc[-i]) - 1) * 100, 2)
                   for n, i in (("1D (%)", 2), ("1W (%)", 6), ("1M (%)", 22), ("3M (%)", 64))}
            ma20 = close.rolling(20).mean().iloc[-1]
            ma50 = close.rolling(50).mean().iloc[-1]
            trend = "🔥 Leading" if cmp > ma20 > ma50 else "📈 Improving" if cmp > ma50 else "❄️ Weak"
            rows.append({"Sector": name, "Level": round(cmp, 2), **ret, "Trend": trend})
        except Exception:
            continue
    if not rows:
        return pd.DataFrame()
    df = pd.DataFrame(rows)
    df["RS (100)"] = ((0.6 * df["3M (%)"] + 0.4 * df["1M (%)"]).rank(pct=True) * 100).round().astype(int)
    return df.sort_values("RS (100)", ascending=False).reset_index(drop=True)


@st.cache_data(ttl=900)
def download_chart(symbol, interval):
    period = "2y" if interval == "1d" else "5y"
    df = yf.Ticker(f"{symbol}.NS").history(period=period, interval=interval).dropna()
    if df.empty:
        raise ValueError("no data")
    c = df["Close"]
    df["MA10"] = c.rolling(10).mean()
    df["MA21"] = c.ewm(span=21, adjust=False).mean()
    df["MA50"] = c.rolling(50).mean()
    df["MA200"] = c.rolling(200).mean()
    df["VOL_MA"] = df["Volume"].rolling(20).mean()
    df["RSI"] = compute_rsi(c)
    df["RSI_MA"] = df["RSI"].rolling(14).mean()
    return df


def fetch_chart(symbol, interval):
    try:
        return download_chart(symbol, interval)
    except Exception:
        return pd.DataFrame()


@st.cache_data(ttl=300)
def load_latest_scan():
    try:
        with open("latest_scan.json", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def render_stock_detail(sym):
    st.button("⬅️ Back to Scanner", on_click=open_stock, args=(None,))
    with st.spinner(f"{sym} chart load ho raha hai..."):
        daily, weekly = fetch_chart(sym, "1d"), fetch_chart(sym, "1wk")
    if daily.empty:
        st.error(f"**{sym}** ka data nahi mila. Thodi der baad try karein.")
        return

    name = nse_master.loc[nse_master["SYMBOL"] == sym, "NAME OF COMPANY"]
    cmp = float(daily["Close"].iloc[-1])
    prev = float(daily["Close"].iloc[-2]) if len(daily) > 1 else cmp
    chg = (cmp / prev - 1) * 100
    from_high = (cmp / float(daily["High"].tail(252).max()) - 1) * 100
    w_rsi = weekly["RSI"].iloc[-1] if not weekly.empty else np.nan
    color = "#15803d" if chg >= 0 else "#dc2626"
    st.markdown(f"""
    <div class="sm-card">
      <b style="font-size:24px">{sym}</b> &nbsp; <b style="font-size:20px">₹{cmp:,.2f}</b>
      <b style="color:{color}">{chg:+.2f}%</b>
      <div style="font-size:13px;color:#6b7280">{name.iloc[0] if not name.empty else sym}</div>
      <div style="font-size:13px">D RSI <b>{daily['RSI'].iloc[-1]:.1f}</b> • W RSI <b>{w_rsi:.1f}</b> • 52W High <b>{from_high:.1f}%</b></div>
    </div>""", unsafe_allow_html=True)

    c1, c2 = st.columns([1.2, 2])
    tf = c1.radio("Interval", ["Daily", "Weekly"], horizontal=True, label_visibility="collapsed")
    rng = c2.radio("Range", ["3M", "6M", "12M", "2Y"], index=1, horizontal=True, label_visibility="collapsed")
    unit = "" if tf == "Daily" else "W"
    mas = [("MA10", "10", "#0d9488"), ("MA21", "21", "#f59e0b"),
           ("MA50", "50", "#3b82f6"), ("MA200", "200", "#9333ea")]
    shown = [col.checkbox(label + unit, value=True) for col, (_, label, _) in zip(st.columns(4), mas)]

    bars = {"3M": 65, "6M": 130, "12M": 252, "2Y": 504} if tf == "Daily" else {"3M": 13, "6M": 26, "12M": 52, "2Y": 104}
    df = (daily if tf == "Daily" else weekly).tail(bars[rng])
    if df.empty:
        st.warning("Is interval ka data nahi mila.")
        return

    fig = make_subplots(rows=3, cols=1, shared_xaxes=True, vertical_spacing=0.02, row_heights=[0.62, 0.16, 0.22])
    fig.add_trace(go.Candlestick(x=df.index, open=df["Open"], high=df["High"], low=df["Low"], close=df["Close"],
                                 increasing_line_color="#16a34a", decreasing_line_color="#dc2626", name=sym), row=1, col=1)
    for on, (column, label, clr) in zip(shown, mas):
        if on:
            fig.add_trace(go.Scatter(x=df.index, y=df[column], name=label + unit, line=dict(color=clr, width=1.5)), row=1, col=1)
    fig.add_hline(y=cmp, line_dash="dash", line_color="#16a34a", line_width=1, row=1, col=1)
    colors = np.where(df["Close"] >= df["Open"], "#16a34a", "#dc2626")
    fig.add_trace(go.Bar(x=df.index, y=df["Volume"], marker_color=colors, opacity=0.55, name="Volume"), row=2, col=1)
    fig.add_trace(go.Scatter(x=df.index, y=df["VOL_MA"], name="Vol 20 avg", line=dict(color="#475569", width=1.2)), row=2, col=1)
    for column, clr in (("RSI", "#2563eb"), ("RSI_MA", "#f59e0b")):
        fig.add_trace(go.Scatter(x=df.index, y=df[column], name=column, line=dict(color=clr, width=1.4)), row=3, col=1)
    for level in (30, 50, 70):
        fig.add_hline(y=level, line_dash="dot", line_color="#94a3b8", line_width=1, row=3, col=1)
    fig.update_layout(height=640, dragmode="pan", hovermode="x unified", xaxis_rangeslider_visible=False,
                      template="plotly_white", paper_bgcolor="#fff", margin=dict(l=8, r=55, t=20, b=10),
                      legend=dict(orientation="h", y=1.01, yanchor="bottom"),
                      yaxis=dict(side="right"), yaxis2=dict(side="right"), yaxis3=dict(side="right", range=[0, 100]))
    if tf == "Daily":
        missing = pd.date_range(df.index[0], df.index[-1]).difference(df.index)
        fig.update_xaxes(rangebreaks=[dict(values=missing.strftime("%Y-%m-%d").tolist())])
    last = df.iloc[-1]
    st.caption(f"O {last['Open']:,.2f} • H {last['High']:,.2f} • L {last['Low']:,.2f} • "
               f"C {last['Close']:,.2f} • Vol {last['Volume'] / 1e5:,.2f} L")
    fig.update_xaxes(showspikes=True, spikemode="across", spikethickness=1, spikedash="dot")
    st.plotly_chart(fig, use_container_width=True, theme=None, config={"scrollZoom": True, "displaylogo": False})
    st.caption(f"[Open in TradingView ↗](https://www.tradingview.com/chart/?symbol=NSE%3A{sym})")


def render_sectors():
    st.subheader("🧭 NSE Sector Strength Leaderboard")
    if st.button("🔄 Refresh Sectors", type="primary"):
        fetch_sector_analysis.clear()
    with st.spinner("Sector indices analyze ho rahe hain..."):
        sec = fetch_sector_analysis()
    if sec.empty:
        fetch_sector_analysis.clear()
        st.warning("Sector data nahi mila. Refresh karein.")
        return
    c1, c2, c3 = st.columns(3)
    c1.metric("Top Sector", sec.iloc[0]["Sector"])
    c2.metric("Best 1M Return", f"{sec['1M (%)'].max()}%")
    c3.metric("Strongest 1D", f"{sec['1D (%)'].max()}%")
    fig = go.Figure(go.Bar(x=sec["Sector"], y=sec["1M (%)"], text=sec["1M (%)"], textposition="outside",
                           marker=dict(color=sec["1M (%)"], colorscale="RdBu")))
    fig.update_layout(title="Sector 1-Month Performance (%)", template="plotly_white", height=380,
                      paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)")
    st.plotly_chart(fig, use_container_width=True)
    st.dataframe(sec, use_container_width=True, hide_index=True)


def render_filters():
    with st.container(border=True):
        st.subheader("🎛️ Custom Filters")
        st.button("🔄 Reset filters", on_click=reset_filters)
        st.radio("Setup Focus", ["All Passed", "Just Broke Out", "Basing (Near High)"], key="setup_tab", horizontal=True)
        cols = st.columns(3)
        labels = {**{k: v[0] for k, v in FLAGS.items()}, **MA_FLAGS}
        for i, (key, label) in enumerate(labels.items()):
            cols[i % 3].checkbox(label, key=key)
        a, b = st.columns(2)
        a.slider("Near 52-week high (Within %)", 1.0, 35.0, step=0.5, key="near_52w_pct")
        a.slider("Volume (Daily vs 20D Avg)", 0.5, 5.0, step=0.1, key="min_daily_vol")
        a.slider("Min Avg Turnover (₹ Cr)", 0.0, 100.0, step=1.0, key="min_turnover")
        a.slider("Min RS Rating", 1, 100, key="min_rs_rating")
        a.slider("Daily RSI Range", 0.0, 100.0, step=1.0, key="d_rsi_range")
        b.slider("Min 1D Change (%)", -10.0, 15.0, step=0.5, key="min_1d_chg")
        b.slider("Min 1M Return (%)", -20.0, 50.0, step=1.0, key="min_1m_ret")
        b.slider("% From 50MA Range", -15.0, 50.0, step=1.0, key="from_50ma_range")
        b.slider("Min Gap Up (%)", -10.0, 10.0, step=0.5, key="min_gap_pct")
        b.slider("Weekly RSI Range", 0.0, 100.0, step=1.0, key="w_rsi_range")


def apply_filters(df):
    s = st.session_state
    lo, hi = s.from_50ma_range
    df = df[(df["pct_below_52w"] <= s.near_52w_pct) & (df["Daily Vol"] >= s.min_daily_vol)
            & (df["RS (100)"] >= s.min_rs_rating) & (df["1D (%)"] >= s.min_1d_chg)
            & (df["1M (%)"] >= s.min_1m_ret) & df["From 50MA (%)"].between(lo, hi)]
    if s.setup_tab == "Just Broke Out":
        df = df[df["is_fresh_bo"]]
    elif s.setup_tab == "Basing (Near High)":
        df = df[~df["is_fresh_bo"]]
    for key, (label, col) in FLAGS.items():
        if s[key]:
            if col in df:
                df = df[df[col].fillna(False).astype(bool)]
            else:
                st.warning(f"'{label}' ka data scan file me nahi hai. Scan dobara chalayein.")
    if s.only_ema_stack:
        df = df[(df["Price (₹)"] > df["EMA21"]) & (df["EMA21"] > df["MA50"]) & (df["MA50"] > df["MA200"])]
    if s.only_above_all_ma:
        df = df[(df["Price (₹)"] > df[["EMA21", "MA50", "MA200"]].max(axis=1))]
    if "Turnover (Cr)" in df:
        df = df[df["Turnover (Cr)"] >= s.min_turnover]
    # RSI / gap filters apply only when moved from default, so missing values are not dropped
    if "Gap (%)" in df and s.min_gap_pct > -10:
        df = df[df["Gap (%)"] >= s.min_gap_pct]
    for col, rng in (("d_rsi", s.d_rsi_range), ("w_rsi", s.w_rsi_range)):
        if col in df and tuple(rng) != (0.0, 100.0):
            df = df[df[col].between(*rng)]
    return df.sort_values(["RS (100)", "Daily Vol"], ascending=False).reset_index(drop=True)


def render_scanner(payload):
    if not payload or not payload.get("stocks"):
        st.info("⏳ `latest_scan.json` nahi mili. GitHub Actions me scan workflow chalayein.")
        return
    if st.session_state.show_filters:
        render_filters()

    updated = payload.get("updated_at", "Latest")
    st.caption(f"🟢 Last Auto-Scan: **{updated}**")
    try:
        when = datetime.strptime(updated, "%d %b %Y, %I:%M %p IST")
        now = datetime.now(timezone(timedelta(hours=5, minutes=30))).replace(tzinfo=None)
        if now - when > timedelta(days=4):
            st.warning("⚠️ Scan data 4 din se purana hai.")
    except ValueError:
        pass

    all_df = pd.DataFrame(payload["stocks"])
    df = apply_filters(all_df)
    m = st.columns(4)
    m[0].metric("Scanned", payload.get("total_scanned", len(all_df)))
    m[1].metric("Matches", len(df))
    m[2].metric("Breakouts", int(df["is_fresh_bo"].sum()))
    m[3].metric("Pocket Pivots", int(df["is_pocket_pivot"].sum()))
    if df.empty:
        st.warning("Koi stock match nahi hua. Filters thode loose karein.")
        return

    with st.expander("📋 Copy Tickers for TradingView"):
        st.code(", ".join("NSE:" + s for s in df["Symbol"]), language="text")

    if st.radio("View", ["📱 Cards", "📊 Table"], horizontal=True) == "📱 Cards":
        badges = [("is_fresh_bo", "bo", "🔥 52W Breakout"), ("is_pocket_pivot", "pp", "⚡ Pocket Pivot"),
                  ("is_stage2", "s2", "Stage 2"), ("above_21", "ema", "Above 21 EMA")]
        for _, r in df.head(st.session_state.card_limit).iterrows():
            tags = "".join(f'<span class="badge badge-{css}">{text}</span>' for col, css, text in badges if r[col])
            if r["Daily Vol"] >= 10:
                tags += '<span class="badge badge-bo">⚠️ Volume outlier</span>'
            clr = "#15803d" if r["1D (%)"] >= 0 else "#dc2626"
            st.markdown(f"""
            <div class="stock-card">
              <b style="font-size:18px">{r['Symbol']}</b>
              <span class="rs-box" style="float:right">RS {int(r['RS (100)'])} ({int(r['RS Δ']):+d})</span>
              <div>{tags}</div>
              <div style="margin-top:8px;font-size:13px">₹{r['Price (₹)']} (<span style="color:{clr}">{r['1D (%)']:+}%</span>)
              • Vol <b>{r['Daily Vol']}x</b> • 52W <b>-{r['pct_below_52w']}%</b></div>
            </div>""", unsafe_allow_html=True)
            st.button(f"📊 Open {r['Symbol']} Chart", key=f"btn_{r['Symbol']}", use_container_width=True,
                      on_click=open_stock, args=(r["Symbol"],))
        if len(df) > st.session_state.card_limit:
            if st.button("⬇️ Load more", use_container_width=True):
                st.session_state.card_limit += 40
                st.rerun()
    else:
        cols = ["Symbol", "Price (₹)", "1D (%)", "RS (100)", "RS Δ", "Daily Vol", "Turnover (Cr)",
                "1M (%)", "From 50MA (%)", "ATR (%)", "MA (21/50/200)"]
        event = st.dataframe(df[[c for c in cols if c in df]], use_container_width=True, hide_index=True,
                             on_select="rerun", selection_mode="single-row", key="pro_table")
        if event.selection.rows:
            open_stock(df.iloc[event.selection.rows[0]]["Symbol"])
            st.rerun()

    st.download_button("⬇️ Download CSV", df.to_csv(index=False).encode("utf-8"),
                       "technofunda_pro_scan.csv", "text/csv", use_container_width=True)


nse_master = get_nse_master()
s1, s2 = st.columns([4.5, 1])
s1.selectbox("Search Stock", nse_master["LABEL"].tolist(), index=None, key="search_box",
             on_change=open_from_search, label_visibility="collapsed",
             placeholder="🔎 Ticker ya company name likhein...")
s2.button("Open Chart", type="primary", use_container_width=True, on_click=open_from_search)

t1, t2 = st.columns([3, 1.3])
mode = t1.radio("Mode", ["📈 Stocks", "🧭 Sectors"], horizontal=True, label_visibility="collapsed")
if mode == "📈 Stocks" and not st.session_state.selected_stock:
    if t2.button("✖️ Hide Filters" if st.session_state.show_filters else "⚙️ Filters", use_container_width=True):
        st.session_state.show_filters = not st.session_state.show_filters
        st.rerun()

if st.session_state.selected_stock:
    render_stock_detail(st.session_state.selected_stock)
elif mode == "🧭 Sectors":
    render_sectors()
else:
    render_scanner(load_latest_scan())
    
