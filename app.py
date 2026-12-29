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
    .sm-card {
        background: #ffffff;
        color: #111827;
        border-radius: 14px;
        padding: 14px 16px;
        margin-bottom: 10px;
        box-shadow: 0 6px 20px rgba(0,0,0,0.28);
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

# BRAND HEADER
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
                "            rows.append({
                "Sector": name,
                "Level": cmp,
                "1D (%)": r_1d,
                "1W (%)": r_1w,
                "1M (%)": r_1m,
                "3M (%)": r_3m,
                "Raw_RS": raw_rs,
                "Trend": trend
            })
            
                
