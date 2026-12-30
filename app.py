import streamlit as st
import pandas as pd
import numpy as np
from datetime import datetime

# Page Configuration
st.set_page_config(
    page_title="TECHNO SCANNER • v4",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="collapsed"
)

# ===== 1. EMERALD & MINT UI + DARK MODE AUTO-FIX CSS =====
st.markdown("""
<style>
/* Compact Layout & Header Spacing */
.block-container {
    padding-top: 1.0rem !important;
    padding-bottom: 2.0rem !important;
    padding-left: 0.75rem !important;
    padding-right: 0.75rem !important;
    max-width: 100% !important;
}
header[data-testid="stHeader"] {
    background: transparent !important;
}

/* Light Mode Variables (Demo 1: Emerald & Mint) */
:root {
    --ts-primary: #0f766e;
    --ts-primary-hover: #115e59;
    --ts-title: #0f766e;
    --ts-subtitle: #475569;
    --ts-card-scanned-bg: #e0f2fe;
    --ts-card-scanned-text: #0c4a6e;
    --ts-card-matches-bg: #dcfce7;
    --ts-card-matches-text: #14532d;
    --ts-card-breakout-bg: #fee2e2;
    --ts-card-breakout-text: #7f1d1d;
    --ts-card-pivot-bg: #fef3c7;
    --ts-card-pivot-text: #78350f;
    --ts-btn-bg: #ffffff;
    --ts-btn-border: #cbd5e1;
    --ts-btn-text: #0f172a;
    --ts-expander-bg: #ecfdf5;
    --ts-expander-border: #a7f3d0;
    --ts-badge-bg: #0f766e;
}

/* Dark Mode Auto-Fix */
@media (prefers-color-scheme: dark) {
    :root {
        --ts-primary: #14b8a6;
        --ts-primary-hover: #0d9488;
        --ts-title: #2dd4bf;
        --ts-subtitle: #94a3b8;
        --ts-card-scanned-bg: #082f49;
        --ts-card-scanned-text: #bae6fd;
        --ts-card-matches-bg: #052e16;
        --ts-card-matches-text: #bbf7d0;
        --ts-card-breakout-bg: #450a0a;
        --ts-card-breakout-text: #fecaca;
        --ts-card-pivot-bg: #451a03;
        --ts-card-pivot-text: #fde68a;
        --ts-btn-bg: #1e293b;
        --ts-btn-border: #334155;
        --ts-btn-text: #f1f5f9;
        --ts-expander-bg: #0f172a;
        --ts-expander-border: #1e293b;
        --ts-badge-bg: #0d9488;
    }
}

/* Brand Header */
.ts-header {
    display: flex;
    align-items: center;
    gap: 8px;
    margin-bottom: 2px;
}
.ts-title {
    font-size: 26px;
    font-weight: 800;
    letter-spacing: -0.5px;
    color: var(--ts-title);
    margin: 0;
    line-height: 1.1;
}
.ts-subtitle {
    font-size: 12px;
    color: var(--ts-subtitle);
    margin: 0 0 10px 0;
}

/* Buttons */
div.stButton > button[kind="primary"] {
    background-color: var(--ts-primary) !important;
    color: #ffffff !important;
    border: 1px solid var(--ts-primary) !important;
    border-radius: 10px !important;
    font-weight: 600 !important;
    padding: 0.4rem 0.65rem !important;
    width: 100%;
}
div.stButton > button[kind="primary"]:hover {
    background-color: var(--ts-primary-hover) !important;
    border-color: var(--ts-primary-hover) !important;
}
div.stButton > button[kind="secondary"] {
    background-color: var(--ts-btn-bg) !important;
    color: var(--ts-btn-text) !important;
    border: 1px solid var(--ts-btn-border) !important;
    border-radius: 10px !important;
    font-weight: 500 !important;
    padding: 0.4rem 0.5rem !important;
    width: 100%;
}

/* Last Auto-Scan Line */
.ts-scan-time {
    font-size: 12px;
    color: var(--ts-subtitle);
    margin: 6px 0 6px 0;
    display: flex;
    align-items: center;
    gap: 6px;
}
.ts-dot {
    width: 8px;
    height: 8px;
    border-radius: 50%;
    background-color: #10b981;
    display: inline-block;
}

/* 4-Column Stat Cards */
.ts-metrics-grid {
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 8px;
    margin: 6px 0 10px 0;
}
.ts-card {
    border-radius: 12px;
    padding: 10px 6px;
    text-align: center;
    font-family: sans-serif;
}
.ts-card .lbl {
    font-size: 11px;
    font-weight: 600;
    opacity: 0.88;
    margin-bottom: 2px;
}
.ts-card .val {
    font-size: 19px;
    font-weight: 800;
    line-height: 1.1;
}
.ts-scanned  { background: var(--ts-card-scanned-bg);  color: var(--ts-card-scanned-text); }
.ts-matches  { background: var(--ts-card-matches-bg);  color: var(--ts-card-matches-text); }
.ts-breakout { background: var(--ts-card-breakout-bg); color: var(--ts-card-breakout-text); }
.ts-pivot    { background: var(--ts-card-pivot-bg);    color: var(--ts-card-pivot-text); }

/* Expander (Copy Tickers) */
div[data-testid="stExpander"] {
    background-color: var(--ts-expander-bg) !important;
    border: 1px solid var(--ts-expander-border) !important;
    border-radius: 10px !important;
    margin-bottom: 10px !important;
}

/* Selection Action Banner */
.ts-selection-bar {
    background-color: var(--ts-badge-bg);
    color: #ffffff;
    padding: 10px 14px;
    border-radius: 10px;
    font-size: 13px;
    font-weight: 600;
    margin: 8px 0;
}
</style>
""", unsafe_allow_html=True)

# ===== 2. SESSION STATE INITIALIZATION =====
if "active_tab" not in st.session_state:
    st.session_state.active_tab = "Stocks"
if "view_mode" not in st.session_state:
    st.session_state.view_mode = "Table"
if "selected_ticker" not in st.session_state:
    st.session_state.selected_ticker = None

# ===== 3. SAMPLE DATA (Replace with your live CSV / Angel One SmartAPI loader) =====
@st.cache_data
def load_scan_data():
    data = [
        {"Select": False, "Symbol": "DIVISLAB",   "Price (₹)": 13290.00, "1D (%)": 0.28,  "RS (100)": 99, "Sector": "Pharma",      "Signal": "Pocket Pivot"},
        {"Select": False, "Symbol": "ATHERENERG", "Price (₹)": 2100.00,  "1D (%)": -2.78, "RS (100)": 99, "Sector": "Auto & EV",   "Signal": "Consolidation"},
        {"Select": False, "Symbol": "LAURUSLABS", "Price (₹)": 2631.30,  "1D (%)": -8.37, "RS (100)": 98, "Sector": "Pharma",      "Signal": "Pullback"},
        {"Select": False, "Symbol": "KRISHANA",   "Price (₹)": 250.03,   "1D (%)": -3.27, "RS (100)": 98, "Sector": "Chemicals",   "Signal": "Pocket Pivot"},
        {"Select": False, "Symbol": "SAILIFE",    "Price (₹)": 2230.00,  "1D (%)": -0.45, "RS (100)": 98, "Sector": "Pharma",      "Signal": "Stage 2"},
        {"Select": False, "Symbol": "ARIS",       "Price (₹)": 187.16,   "1D (%)": 0.61,  "RS (100)": 98, "Sector": "Infra",       "Signal": "Breakout"},
        {"Select": False, "Symbol": "GLENMARK",   "Price (₹)": 3412.50,  "1D (%)": 3.01,  "RS (100)": 98, "Sector": "Pharma",      "Signal": "Breakout"},
        {"Select": False, "Symbol": "LUMAXTECH",  "Price (₹)": 2750.20,  "1D (%)": 1.24,  "RS (100)": 98, "Sector": "Auto Ancil",  "Signal": "Pocket Pivot"},
    ]
    return pd.DataFrame(data)

df = load_scan_data()

# ===== 4. HEADER =====
st.markdown("""
<div class="ts-header">
    <span style="font-size:26px;">📊</span>
    <span class="ts-title">TECHNO SCANNER</span>
</div>
<div class="ts-subtitle">All-NSE Technical Breakout • Pro Candlestick Charts • Sector Strength • v4</div>
""", unsafe_allow_html=True)

# ===== 5. SEARCH + OPEN CHART ON ONE LINE =====
c_search, c_open = st.columns([1.4, 1.0], gap="small")
with c_search:
    chosen_ticker = st.selectbox(
        "Ticker search",
        options=df["Symbol"].tolist(),
        index=None,
        placeholder="🔎 Ticker ya company...",
        label_visibility="collapsed"
    )
with c_open:
    if st.button("Open Chart", type="primary", use_container_width=True):
        if chosen_ticker:
            st.session_state.selected_ticker = chosen_ticker
            st.toast(f"Opening {chosen_ticker} chart on TradingView...")
        else:
            st.warning("Pehle ticker select karein.")

# ===== 6. NAVIGATION BUTTONS (Stocks / Sectors / Filters) ON ONE LINE =====
b1, b2, b3 = st.columns(3, gap="small")
with b1:
    if st.button("📈 Stocks", type="primary" if st.session_state.active_tab == "Stocks" else "secondary", use_container_width=True):
        st.session_state.active_tab = "Stocks"
        st.rerun()
with b2:
    if st.button("🧭 Sectors", type="primary" if st.session_state.active_tab == "Sectors" else "secondary", use_container_width=True):
        st.session_state.active_tab = "Sectors"
        st.rerun()
with b3:
    if st.button("⚙️ Filters", type="primary" if st.session_state.active_tab == "Filters" else "secondary", use_container_width=True):
        st.session_state.active_tab = "Filters"
        st.rerun()

# ===== 7. LAST AUTO-SCAN & 4-CARD METRICS =====
last_scan_str = "30 Dec 2026, 11:36 PM IST"
st.markdown(f'<div class="ts-scan-time"><span class="ts-dot"></span> Last Auto-Scan: <b>{last_scan_str}</b></div>', unsafe_allow_html=True)

total_scanned = 2240
total_matches = 210
total_breakouts = 11
total_pivots = 79

st.markdown(f"""
<div class="ts-metrics-grid">
    <div class="ts-card ts-scanned">
        <div class="lbl">Scanned</div>
        <div class="val">{total_scanned}</div>
    </div>
    <div class="ts-card ts-matches">
        <div class="lbl">Matches</div>
        <div class="val">{total_matches}</div>
    </div>
    <div class="ts-card ts-breakout">
        <div class="lbl">Breakouts</div>
        <div class="val">{total_breakouts}</div>
    </div>
    <div class="ts-card ts-pivot">
        <div class="lbl">Pocket Pivots</div>
        <div class="val">{total_pivots}</div>
    </div>
</div>
""", unsafe_allow_html=True)

# ===== 8. COPY TICKERS FOR TRADINGVIEW =====
with st.expander("📋 Copy Tickers for TradingView"):
    tv_list = ", ".join([f"NSE:{sym}" for sym in df["Symbol"].tolist()])
    st.code(tv_list, language="text")

# ===== 9. MAIN CONTENT BY TAB =====
if st.session_state.active_tab == "Stocks":
    # Table / Cards toggle buttons on one line
    v1, v2 = st.columns(2, gap="small")
    with v1:
        if st.button("📊 Table", type="primary" if st.session_state.view_mode == "Table" else "secondary", use_container_width=True):
            st.session_state.view_mode = "Table"
            st.rerun()
    with v2:
        if st.button("🗂️ Cards", type="primary" if st.session_state.view_mode == "Cards" else "secondary", use_container_width=True):
            st.session_state.view_mode = "Cards"
            st.rerun()

    if st.session_state.view_mode == "Table":
        edited_df = st.data_editor(
            df[["Select", "Symbol", "Price (₹)", "1D (%)", "RS (100)", "Signal"]],
            hide_index=True,
            use_container_width=True,
            column_config={
                "Select": st.column_config.CheckboxColumn("", default=False, width="small"),
                "Symbol": st.column_config.TextColumn("Symbol", width="medium"),
                "Price (₹)": st.column_config.NumberColumn("Price (₹)", format="₹%.2f"),
                "1D (%)": st.column_config.NumberColumn("1D (%)", format="%.2f%%"),
                "RS (100)": st.column_config.NumberColumn("RS (100)", format="%d"),
                "Signal": st.column_config.TextColumn("Signal"),
            },
            disabled=["Symbol", "Price (₹)", "1D (%)", "RS (100)", "Signal"],
            key="stock_table_editor"
        )

        # Selection Action Bar (Matches your Demo 1 Selection Active mockup)
        selected_rows = edited_df[edited_df["Select"] == True]
        if not selected_rows.empty:
            sel_symbols = selected_rows["Symbol"].tolist()
            st.markdown(f'<div class="ts-selection-bar">✅ {len(sel_symbols)} Selected: {", ".join(sel_symbols)}</div>', unsafe_allow_html=True)
            a1, a2 = st.columns(2, gap="small")
            with a1:
                st.code(", ".join([f"NSE:{s}" for s in sel_symbols]), language="text")
            with a2:
                first_sym = sel_symbols[0]
                st.link_button(
                    f"↗ Open {first_sym} on TradingView",
                    url=f"https://www.tradingview.com/chart/?symbol=NSE:{first_sym}",
                    use_container_width=True
                )
    else:
        for _, row in df.iterrows():
            color = "#10b981" if row["1D (%)"] >= 0 else "#ef4444"
            with st.container(border=True):
                c1, c2, c3 = st.columns([2, 1.5, 1])
                c1.markdown(f"**{row['Symbol']}** · `{row['Sector']}`")
                c2.markdown(f"**₹{row['Price (₹)']:.2f}** (<span style='color:{color}'>{row['1D (%)']:+.2f}%</span>)", unsafe_allow_html=True)
                c3.markdown(f"RS: **{row['RS (100)']}**")

elif st.session_state.active_tab == "Sectors":
    st.subheader("Sector Strength Summary")
    sec_df = df.groupby("Sector", as_index=False).agg(
        Stocks=("Symbol", "count"),
        Avg_RS=("RS (100)", "mean"),
        Avg_1D=("1D (%)", "mean")
    ).sort_values("Avg_RS", ascending=False)
    st.dataframe(sec_df, hide_index=True, use_container_width=True)

elif st.session_state.active_tab == "Filters":
    st.subheader("Technical Filters")
    min_rs = st.slider("Minimum RS (100)", 0, 100, 80)
    signals = st.multiselect("Signal Type", df["Signal"].unique().tolist(), default=df["Signal"].unique().tolist())
    filtered = df[(df["RS (100)"] >= min_rs) & (df["Signal"].isin(signals))]
    st.info(f"Matching stocks: {len(filtered)}")
    st.dataframe(filtered[["Symbol", "Price (₹)", "1D (%)", "RS (100)", "Signal"]], hide_index=True, use_container_width=True)
