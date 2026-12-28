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
st.caption("Pure Technical • Click any row for Chart & Details • 20/50/200 MA • Stage 2 • RS (Max 100)")

# Sidebar Filters (RSI filter hata diya hai)
st.sidebar.header("⚙️ Technical Filters")
near_52w_pct = st.sidebar.slider("52W High ke andar (%)", 1.0, 35.0, 20.0, 0.5)
min_daily_vol = st.sidebar.slider("Min Daily Vol Ratio (vs 20D Avg)", 0.5, 5.0, 1.0, 0.1)
min_rs_rating = st.sidebar.slider("Min RS Rating (1–100 Scale)", 1, 100, 60, 1)
only_stage2 = st.sidebar.checkbox("Only Stage 2 Stocks", value=False)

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

# Session State initialize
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
                high = hist["High"]
                low = hist["Low"]
                vol = hist["Volume"]
                cmp = round(float(close.iloc[-1]), 2)

                # 52-Week High Check
                prev_52w_high = float(high.iloc[-253:-1].max())
                curr_52w_high = float(high.iloc[-252:].max())
                if curr_52w_high <= 0:
                    continue
                pct_below_52w = round(((curr_52w_high - cmp) / curr_52w_high) * 100, 2)

                # Moving Averages (20, 50, 200 SMA)
                ma20 = float(close.rolling(20).mean().iloc[-1])
                ma50 = float(close.rolling(50).mean().iloc[-1])
                ma200 = float(close.rolling(200).mean().iloc[-1])
                ma200_prev = float(close.rolling(200).mean().iloc[-21])

                above_20 = cmp > ma20
                above_50 = cmp > ma50
                above_200 = cmp > ma200
                ma_checklist = f"{'✅' if above_20 else '❌'} {'✅' if above_50 else '❌'} {'✅' if above_200 else '❌'}"
                dist_50ma = round(((cmp - ma50) / ma50) * 100, 2) if ma50 > 0 else 0.0

                # Stage 2 Check
                is_stage2 = (cmp > ma50 > ma200) and (ma200 >= ma200_prev) and (pct_below_52w <= 25.0)

                # Daily Volume Ratio (vs 20-Day Avg) - har din accurate kaam karega
                curr_vol = float(vol.iloc[-1])
                avg_20d_vol = float(vol.iloc[-21:-1].mean())
                daily_vol_ratio = round(curr_vol / avg_20d_vol, 2) if avg_20d_vol > 0 else 0.0

                # 1-Month Return (~21 trading days)
                c_1m = float(close.iloc[-22]) if len(close) >= 22 else float(close.iloc[0])
                ret_1m = round(((cmp - c_1m) / c_1m) * 100, 2) if c_1m > 0 else 0.0

                # ATR % (14-Day Average True Range / Price)
                prev_close = close.shift(1)
                tr = pd.concat([
                    high - low,
                    (high - prev_close).abs(),
                    (low - prev_close).abs()
                ], axis=1).max(axis=1)
                atr_14 = float(tr.rolling(14).mean().iloc[-1])
                atr_pct = round((atr_14 / cmp) * 100, 2) if cmp > 0 else 0.0

                # Weighted RS Raw Score (3M + 6M)
                c_3m = float(close.iloc[-64]) if len(close) >= 64 else float(close.iloc[0])
                c_6m = float(close.iloc[-127]) if len(close) >= 127 else float(close.iloc[0])
                ret_3m = ((cmp - c_3m) / c_3m) * 100 if c_3m > 0 else 0
                ret_6m = ((cmp - c_6m) / c_6m) * 100 if c_6m > 0 else 0
                raw_rs = (0.6 * ret_3m) + (0.4 * ret_6m)

                tag = "🔥 FRESH 52W BO" if cmp > prev_52w_high else f"-{pct_below_52w}%"

                all_candidates.append({
                    "Symbol": sym,
                    "Price (₹)": cmp,
                    "52W High %": tag,
                    "pct_below_52w": pct_below_52w,
                    "Daily Vol (20D)": daily_vol_ratio,
                    "1M Return (%)": ret_1m,
                    "From 50MA (%)": dist_50ma,
                    "ATR (%)": atr_pct,
                    "Raw_RS": raw_rs,
                    "MA (20/50/200)": ma_checklist,
                    "Stage 2": "✅ Stage 2" if is_stage2 else "⏳ Base",
                    "is_stage2": is_stage2,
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
    df_all["RS (100)"] = (df_all["Raw_RS"].rank(pct=True) * 100).round(0).astype(int).clip(1, 100)

    st.session_state.scan_df = df_all
    st.session_state.total_scanned = len(symbols)
    st.session_state.selected_stock = None

# ---------------------------------------------------------
# DETAIL PAGE VIEW (Jab kisi stock par click ho)
# ---------------------------------------------------------
if st.session_state.selected_stock and st.session_state.scan_df is not None:
    sym = st.session_state.selected_stock
    row = st.session_state.scan_df[st.session_state.scan_df["Symbol"] == sym].iloc[0]

    if st.button("⬅️ Back to Scanner Table"):
        st.session_state.selected_stock = None
        st.rerun()

    st.subheader(f"📈 {sym} — Complete Technical View")

    d1, d2, d3, d4, d5 = st.columns(5)
    d1.metric("Price", f"₹{row['Price (₹)']}")
    d2.metric("RS Rating", f"{row['RS (100)']} / 100")
    d3.metric("Daily Vol (20D)", f"{row['Daily Vol (20D)']}x")
    d4.metric("1M Return", f"{row['1M Return (%)']}%")
    d5.metric("Stage", row["Stage 2"])

    d6, d7, d8, d9 = st.columns(4)
    d6.metric("52W High %", row["52W High %"])
    d7.metric("From 50MA", f"{row['From 50MA (%)']}%")
    d8.metric("ATR % (Volatility)", f"{row['ATR (%)']}%")
    d9.metric("MA (20/50/200)", row["MA (20/50/200)"])

    st.markdown(
        f"**SMA Levels:** 20 SMA: `₹{row['MA20']}` | 50 SMA: `₹{row['MA50']}` | 200 SMA: `₹{row['MA200']}`  •  "
        f"[Open in TradingView ↗](https://www.tradingview.com/chart/?symbol=NSE%3A{sym})"
    )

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

        fig.add_trace(go.Candlestick(
            x=chart_df.index,
            open=chart_df["Open"],
            high=chart_df["High"],
            low=chart_df["Low"],
            close=chart_df["Close"],
            name="Price"
        ), row=1, col=1)

        fig.add_trace(go.Scatter(x=chart_df.index, y=chart_df["MA20"], name="20 SMA", line=dict(color="#2962FF", width=1.4)), row=1, col=1)
        fig.add_trace(go.Scatter(x=chart_df.index, y=chart_df["MA50"], name="50 SMA", line=dict(color="#FF6D00", width=1.6)), row=1, col=1)
        fig.add_trace(go.Scatter(x=chart_df.index, y=chart_df["MA200"], name="200 SMA", line=dict(color="#D50000", width=1.8)), row=1, col=1)

        vol_colors = ["#26a69a" if c >= o else "#ef5350" for c, o in zip(chart_df["Close"], chart_df["Open"])]
        fig.add_trace(go.Bar(x=chart_df.index, y=chart_df["Volume"], name="Volume", marker_color=vol_colors), row=2, col=1)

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

# ---------------------------------------------------------
# MAIN SCANNER TABLE VIEW
# ---------------------------------------------------------
else:
    if st.button("🚀 Start Full Technical Scan", type="primary", use_container_width=True):
        run_technical_scan()

    if st.session_state.scan_df is not None:
        df_all = st.session_state.scan_df

        df_filtered = df_all[
            (df_all["pct_below_52w"] <= near_52w_pct) &
            (df_all["Daily Vol (20D)"] >= min_daily_vol) &
            (df_all["RS (100)"] >= min_rs_rating)
        ]
        if only_stage2:
            df_filtered = df_filtered[df_filtered["is_stage2"]]

        df_filtered = df_filtered.sort_values(
            by=["RS (100)", "Daily Vol (20D)"],
            ascending=[False, False]
        ).reset_index(drop=True)

        c1, c2, c3 = st.columns(3)
        c1.metric("Stocks Scanned", st.session_state.total_scanned)
        c2.metric("Passed Filters", len(df_filtered))
        c3.metric("Top RS Rating", int(df_filtered["RS (100)"].max()) if not df_filtered.empty else 0)

        show_cols = [
            "Symbol", "Price (₹)", "52W High %", "RS (100)",
            "Daily Vol (20D)", "1M Return (%)", "From 50MA (%)",
            "ATR (%)", "MA (20/50/200)", "Stage 2"
        ]

        if not df_filtered.empty:
            st.caption("💡 **Tip:** Kisi bhi stock ka chart aur full details kholne ke liye table ke left side uski **row / checkbox** par click karein.")

            event = st.dataframe(
                df_filtered[show_cols],
                use_container_width=True,
                hide_index=True,
                on_select="rerun",
                selection_mode="single-row",
                key="scanner_table"
            )

            # Row click hone par direct next detail page par navigate
            if event and event.selection and event.selection.rows:
                clicked_idx = event.selection.rows[0]
                st.session_state.selected_stock = df_filtered.iloc[clicked_idx]["Symbol"]
                st.rerun()

            csv = df_filtered[show_cols].to_csv(index=False).encode("utf-8")
            st.download_button(
                "⬇️ Download Filtered CSV",
                csv,
                "nse_technical_scan.csv",
                "text/csv",
                use_container_width=True
            )
        else:
            st.warning("Current filters par koi stock match nahi hua. Sidebar se filters thode loose karein.")
            
