import io
import requests
import yfinance as yf
import pandas as pd
import numpy as np
import streamlit as st
import plotly.graph_objects as go
from plotly.subplots import make_subplots

st.set_page_config(page_title="All-NSE Technical Breakout Scanner", page_icon="📊", layout="wide")

st.title("📊 All-NSE Technical Breakout Scanner")
st.caption("Pure Technical • 20/50/200 MA • Stage 2 • RS (Max 100) • RSI > MA • Interactive Charts")

# Sidebar Filters
st.sidebar.header("⚙️ Technical Filters")
near_52w_pct = st.sidebar.slider("52W High ke andar (%)", 1.0, 30.0, 15.0, 0.5)
min_vol_ratio = st.sidebar.slider("Min Weekly Vol Ratio (vs 10W Avg)", 0.5, 5.0, 1.2, 0.1)
min_rs_rating = st.sidebar.slider("Min RS Rating (1–100 Scale)", 1, 100, 60, 1)
only_stage2 = st.sidebar.checkbox("Only Stage 2 Stocks", value=False)
only_rsi_above_ma = st.sidebar.checkbox("Only RSI > RSI MA", value=False)

max_stocks = st.sidebar.number_input(
    "Scan limit (0 = All NSE ~2600+ stocks)",
    min_value=0,
    max_value=3500,
    value=0,
    step=100,
    help="Poore NSE ke liye 0 rakhein."
)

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
def fetch_stock_daily_chart(symbol):
    df = yf.Ticker(f"{symbol}.NS").history(period="1y", interval="1d")
    if df.empty:
        return df
    df["MA20"] = df["Close"].rolling(20).mean()
    df["MA50"] = df["Close"].rolling(50).mean()
    df["MA200"] = df["Close"].rolling(200).mean()
    df["RSI"] = compute_rsi(df["Close"], 14)
    df["RSI_MA"] = df["RSI"].rolling(14).mean()
    return df

# Session State initialize karein taaki stock click karne par scan data na ude
if "scan_df" not in st.session_state:
    st.session_state.scan_df = None
if "total_scanned" not in st.session_state:
    st.session_state.total_scanned = 0
if "selected_stock" not in st.session_state:
    st.session_state.selected_stock = None

def run_technical_scan():
    with st.spinner("NSE stock list fetch ho rahi hai..."):
        symbols = get_all_nse_symbols()
        if max_stocks > 0:
            symbols = symbols[:int(max_stocks)]

    st.info(f"Scanning **{len(symbols)}** NSE stocks (Pure Technical Mode)...")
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
                cmp = round(float(close.iloc[-1]), 2)

                # 52-Week High Check
                prev_52w_high = float(hist["High"].iloc[-253:-1].max())
                curr_52w_high = float(hist["High"].iloc[-252:].max())
                if curr_52w_high <= 0:
                    continue
                pct_below_52w = round(((curr_52w_high - cmp) / curr_52w_high) * 100, 2)

                # Moving Averages (20, 50, 200 SMA)
                ma20 = float(close.rolling(20).mean().iloc[-1])
                ma50 = float(close.rolling(50).mean().iloc[-1])
                ma200 = float(close.rolling(200).mean().iloc[-1])
                ma200_prev = float(close.rolling(200).mean().iloc[-21])  # 1 mahina pehle

                above_20 = cmp > ma20
                above_50 = cmp > ma50
                above_200 = cmp > ma200
                ma_checklist = f"{'✅' if above_20 else '❌'} {'✅' if above_50 else '❌'} {'✅' if above_200 else '❌'}"

                # Stage 2 Check (Price > 50 > 200 & 200 MA rising & within 25% of 52W High)
                is_stage2 = (cmp > ma50 > ma200) and (ma200 >= ma200_prev) and (pct_below_52w <= 25.0)

                # Weekly Resample for Volume Ratio & RSI
                wk = hist.resample("W").agg({
                    "Open": "first",
                    "High": "max",
                    "Low": "min",
                    "Close": "last",
                    "Volume": "sum"
                }).dropna()
                if len(wk) < 30:
                    continue

                curr_wk_vol = float(wk["Volume"].iloc[-1])
                avg_10w_vol = float(wk["Volume"].iloc[-11:-1].mean())
                vol_ratio = round(curr_wk_vol / avg_10w_vol, 2) if avg_10w_vol > 0 else 0.0

                # RSI(14) & RSI MA(14)
                rsi_series = compute_rsi(wk["Close"], 14)
                rsi_val = round(float(rsi_series.iloc[-1]), 2)
                rsi_ma_val = round(float(rsi_series.rolling(14).mean().iloc[-1]), 2)
                rsi_above_ma = rsi_val > rsi_ma_val

                # Raw 6-month (26W) weighted return for RS Percentile Ranking
                c_13w = float(wk["Close"].iloc[-14]) if len(wk) >= 14 else float(wk["Close"].iloc[0])
                c_26w = float(wk["Close"].iloc[-27]) if len(wk) >= 27 else float(wk["Close"].iloc[0])
                ret_13w = ((cmp - c_13w) / c_13w) * 100 if c_13w > 0 else 0
                ret_26w = ((cmp - c_26w) / c_26w) * 100 if c_26w > 0 else 0
                raw_rs = (0.6 * ret_13w) + (0.4 * ret_26w)

                tag = "🔥 FRESH 52W BO" if cmp > prev_52w_high else f"Near 52W (-{pct_below_52w}%)"

                all_candidates.append({
                    "Symbol": sym,
                    "Price (₹)": cmp,
                    "Breakout Status": tag,
                    "pct_below_52w": pct_below_52w,
                    "Vol Ratio (10W)": vol_ratio,
                    "Raw_RS": raw_rs,
                    "MA Check (20/50/200)": ma_checklist,
                    "Stage 2": "✅ Stage 2" if is_stage2 else "⏳ Base",
                    "is_stage2": is_stage2,
                    "RSI (W)": rsi_val,
                    "RSI MA": rsi_ma_val,
                    "RSI > MA": "✅" if rsi_above_ma else "❌",
                    "rsi_above_ma": rsi_above_ma,
                    "MA20": round(ma20, 2),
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

    # RS Rating on 1 to 100 Scale (Sabse strong stock = 100, baaki uske compare mein)
    df_all["RS (100)"] = (df_all["Raw_RS"].rank(pct=True) * 100).round(0).astype(int)
    df_all["RS (100)"] = df_all["RS (100)"].clip(1, 100)

    # Save full scanned universe in session state
    st.session_state.scan_df = df_all
    st.session_state.total_scanned = len(symbols)
    st.session_state.selected_stock = None

# Start Scan Button
if st.button("🚀 Start Full Technical Scan", type="primary", use_container_width=True):
    run_technical_scan()

# Display Results if available
if st.session_state.scan_df is not None:
    df_all = st.session_state.scan_df

    # Apply sidebar filters dynamically (instant without re-scanning!)
    df_filtered = df_all[
        (df_all["pct_below_52w"] <= near_52w_pct) &
        (df_all["Vol Ratio (10W)"] >= min_vol_ratio) &
        (df_all["RS (100)"] >= min_rs_rating)
    ]
    if only_stage2:
        df_filtered = df_filtered[df_filtered["is_stage2"]]
    if only_rsi_above_ma:
        df_filtered = df_filtered[df_filtered["rsi_above_ma"]]

    df_filtered = df_filtered.sort_values(
        by=["RS (100)", "Vol Ratio (10W)"],
        ascending=[False, False]
    )

    # Top Metrics
    c1, c2, c3 = st.columns(3)
    c1.metric("Stocks Scanned", st.session_state.total_scanned)
    c2.metric("Passed Filters", len(df_filtered))
    c3.metric("Top RS Rating", int(df_filtered["RS (100)"].max()) if not df_filtered.empty else 0)

    # Detail Page View (Jab koi stock select ho)
    if st.session_state.selected_stock:
        sym = st.session_state.selected_stock
        row = df_all[df_all["Symbol"] == sym].iloc[0]

        st.divider()
        if st.button("⬅️ Back to Scanner Table"):
            st.session_state.selected_stock = None
            st.rerun()

        st.subheader(f"📈 {sym} — Technical Detail & Chart")

        d1, d2, d3, d4, d5 = st.columns(5)
        d1.metric("Price", f"₹{row['Price (₹)']}")
        d2.metric("RS Rating", f"{row['RS (100)']} / 100")
        d3.metric("Vol Ratio", f"{row['Vol Ratio (10W)']}x")
        d4.metric("Stage", row["Stage 2"])
        d5.metric("RSI / MA", f"{row['RSI (W)']} / {row['RSI MA']}")

        st.markdown(
            f"**MA Levels:** 20 SMA: `₹{row['MA20']}` | 50 SMA: `₹{row['MA50']}` | 200 SMA: `₹{row['MA200']}` "
            f"({row['MA Check (20/50/200)']})  •  "
            f"[Open in TradingView ↗](https://www.tradingview.com/chart/?symbol=NSE%3A{sym})"
        )

        # Interactive Technical Chart (Candlestick + 20/50/200 MA + Volume + RSI)
        with st.spinner(f"{sym} ka technical chart load ho raha hai..."):
            chart_df = fetch_stock_daily_chart(sym)

        if not chart_df.empty:
            fig = make_subplots(
                rows=3, cols=1,
                shared_xaxes=True,
                vertical_spacing=0.04,
                row_heights=[0.55, 0.2, 0.25],
                subplot_titles=(f"{sym} Daily Price & 20/50/200 SMA", "Volume", "RSI (14) vs MA (14)")
            )

            # Candlestick
            fig.add_trace(go.Candlestick(
                x=chart_df.index,
                open=chart_df["Open"],
                high=chart_df["High"],
                low=chart_df["Low"],
                close=chart_df["Close"],
                name="Price"
            ), row=1, col=1)

            # Moving Averages
            fig.add_trace(go.Scatter(x=chart_df.index, y=chart_df["MA20"], name="20 SMA", line=dict(color="#2962FF", width=1.4)), row=1, col=1)
            fig.add_trace(go.Scatter(x=chart_df.index, y=chart_df["MA50"], name="50 SMA", line=dict(color="#FF6D00", width=1.6)), row=1, col=1)
            fig.add_trace(go.Scatter(x=chart_df.index, y=chart_df["MA200"], name="200 SMA", line=dict(color="#D50000", width=1.8)), row=1, col=1)

            # Volume
            vol_colors = ["#26a69a" if c >= o else "#ef5350" for c, o in zip(chart_df["Close"], chart_df["Open"])]
            fig.add_trace(go.Bar(x=chart_df.index, y=chart_df["Volume"], name="Volume", marker_color=vol_colors), row=2, col=1)

            # RSI & RSI MA
            fig.add_trace(go.Scatter(x=chart_df.index, y=chart_df["RSI"], name="RSI(14)", line=dict(color="#7E57C2", width=1.5)), row=3, col=1)
            fig.add_trace(go.Scatter(x=chart_df.index, y=chart_df["RSI_MA"], name="RSI MA(14)", line=dict(color="#FFA726", width=1.4)), row=3, col=1)
            fig.add_hline(y=70, line_dash="dash", line_color="red", row=3, col=1)
            fig.add_hline(y=50, line_dash="dot", line_color="gray", row=3, col=1)

            fig.update_layout(
                height=720,
                xaxis_rangeslider_visible=False,
                template="plotly_white",
                margin=dict(l=10, r=10, t=40, b=10),
                legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1)
            )
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.warning("Chart data load nahi ho paya.")

    # Main Table View
    else:
        show_cols = [
            "Symbol", "Price (₹)", "Breakout Status", "RS (100)",
            "Vol Ratio (10W)", "MA Check (20/50/200)", "Stage 2",
            "RSI (W)", "RSI MA", "RSI > MA"
        ]

        if not df_filtered.empty:
            st.write("### 👇 Kisi bhi stock ka Chart & Detail dekhne ke liye niche select karein")
            pick_col, btn_col = st.columns([3, 1])
            with pick_col:
                chosen = st.selectbox(
                    "Select Stock",
                    options=df_filtered["Symbol"].tolist(),
                    label_visibility="collapsed"
                )
            with btn_col:
                if st.button("📊 Open Chart", use_container_width=True):
                    st.session_state.selected_stock = chosen
                    st.rerun()

            st.dataframe(df_filtered[show_cols], use_container_width=True, hide_index=True)

            csv = df_filtered[show_cols].to_csv(index=False).encode("utf-8")
            st.download_button(
                "⬇️ Download Filtered CSV",
                csv,
                "nse_technical_scan.csv",
                "text/csv",
                use_container_width=True
            )
        else:
            st.warning("Current filters par koi stock match nahi hua. Sidebar se filters thode loose karein (scan dobara karne ki zaroorat nahi hai!).")
            
