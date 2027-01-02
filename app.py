import base64
import io
import json
import os
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import requests
import streamlit as st
import streamlit.components.v1 as components
import yfinance as yf

APP_NAME = "TECHNO SCANNER"  # naam yahan badlein

st.set_page_config(page_title=APP_NAME, page_icon="logo.png" if os.path.exists("logo.png") else "📈", layout="wide")

# Persist Dark/Light mode in browser localStorage (via st.components.v2) AND URL query_params fallback
if "dark_mode" not in st.session_state:
    qp_theme = st.query_params.get("theme", "")
    st.session_state.dark_mode = qp_theme in ("dark", "midnight")

THEME_STORE_JS = """
export default function ({ data, setStateValue }) {
  const KEY = "techno_scanner_theme";
  let stored = "";
  try {
    if (data && data.value !== null) localStorage.setItem(KEY, data.value);
    stored = localStorage.getItem(KEY) || "";
  } catch (e) {}
  setStateValue("stored", stored);
}
"""

def sync_theme():
    if not hasattr(st.components, "v2"):
        return
    tstore = st.components.v2.component("theme_store", js=THEME_STORE_JS)
    res = tstore(key="theme_store", data={"value": st.session_state.get("theme_save_val")},
                 on_stored_change=lambda: None)
    if res.stored is None or st.session_state.get("theme_loaded"):
        return
    st.session_state.theme_loaded = True
    if res.stored in ("dark", "light", "midnight"):  # purana midnight = dark
        saved_dark = (res.stored != "light")
        if st.session_state.dark_mode != saved_dark:
            st.session_state.dark_mode = saved_dark
            st.query_params["theme"] = res.stored
            st.rerun()

sync_theme()
DARK = st.session_state.dark_mode

if DARK:
    bg = "linear-gradient(160deg,#0b1120 0%,#111827 55%,#1e1b4b 100%)"
    text = "#f8fafc"
    subtext = "#94a3b8"
    card_bg = "#1e293b"
    card_border = "#334155"
    btn_bg = "#1e293b"
    btn_border = "#475569"
    btn_text = "#f8fafc"
    select_bg = "#1e293b"
    m_blue, m_green, m_red, m_yellow = "#1e3a8a", "#064e3b", "#881337", "#78350f"
    m_label_clr, m_val_clr = "#cbd5e1", "#ffffff"
    title_clr = "#a5b4fc"
else:
    bg = "linear-gradient(160deg,#eef6ff 0%,#f5f0ff 50%,#fff4ec 100%)"
    text = "#0f172a"
    subtext = "#334155"
    card_bg = "#ffffff"
    card_border = "#e2e8f0"
    btn_bg = "#ffffff"
    btn_border = "#cbd5e1"
    btn_text = "#0f172a"
    select_bg = "#ffffff"
    m_blue, m_green, m_red, m_yellow = "#e0f2fe", "#dcfce7", "#ffe4e6", "#fef3c7"
    m_label_clr, m_val_clr = "#334155", "#0f172a"
    title_clr = "#4338ca"

st.markdown(f"""
<style>
.block-container {{padding-top: 3.1rem !important; padding-bottom: 1rem !important; max-width: 100%;}}
div[data-testid="stVerticalBlock"] {{gap: 0.4rem !important;}}
.stApp {{background:{bg}; color:{text};}}
header[data-testid="stHeader"] {{background:transparent; height: 2.6rem;}}
h1,h2,h3,label,p,.stCaption,div[data-testid="stMetricValue"],div[data-testid="stMetricLabel"] {{color:{text} !important;}}
h1 {{color:{title_clr} !important; padding: 0 !important; margin: 0 !important; font-size: 1.6rem !important;}}
.stCaption {{margin-top: -0.2rem !important; margin-bottom: 0.2rem !important; color:{subtext} !important;}}
.stButton > button, .stDownloadButton > button {{background:{btn_bg}; color:{btn_text}; border:1px solid {btn_border}; border-radius:8px; padding: 0.35rem 0.5rem; min-height: 2.2rem;}}
.stButton > button[kind="primary"] {{background:linear-gradient(90deg,#6366f1,#0ea5e9); border:none;}}
.stButton > button[kind="primary"] p {{color:#fff !important;}}
.stDownloadButton > button {{background:{"#064e3b" if DARK else "#ecfdf5"}; border-color:{"#059669" if DARK else "#a7f3d0"};}}
div[data-baseweb="select"] > div {{background:{select_bg}; color:{text}; border-color:{btn_border};}}

/* Fix dataframe floating toolbar overlapping buttons on mobile */
div[data-testid="stDataFrame"] {{
  position: relative;
  z-index: 1;
  border-radius: 10px;
  border: 1px solid {card_border};
}}
div[data-testid="stDataFrame"] canvas {{
  filter: {"invert(0.92) hue-rotate(180deg)" if DARK else "none"};
}}
/* Table ki heading row: app jaisa rang aur gehra font. Table canvas hai, isliye upar se 2 layer */
div[data-testid="stDataFrame"]::before, div[data-testid="stDataFrame"]::after {{
  content: ""; position: absolute; top: 0; left: 0; right: 0; height: 36px;
  pointer-events: none; border-radius: 10px 10px 0 0;
}}
div[data-testid="stDataFrame"]::before {{ backdrop-filter: contrast(6); -webkit-backdrop-filter: contrast(6); z-index: 2; }}
div[data-testid="stDataFrame"]::after {{
  background: {"linear-gradient(90deg,#312e81,#0c4a6e)" if DARK else "linear-gradient(90deg,#c7d2fe,#bae6fd)"};
  mix-blend-mode: {"screen" if DARK else "multiply"}; z-index: 3;
}}
/* Dark/Light button chhota, right side me */
/* title wali line: title ko poori jagah, button bilkul right me */
div[data-testid="stHorizontalBlock"]:has(.st-key-theme_toggle) {{ align-items: center; }}
div[data-testid="stHorizontalBlock"]:has(.st-key-theme_toggle) > div:first-child {{ flex: 1 1 auto !important; }}
div[data-testid="stHorizontalBlock"]:has(.st-key-theme_toggle) > div:last-child {{ flex: 0 0 auto !important; width: auto !important; margin-left: auto; }}
.st-key-theme_toggle button {{ width: auto !important; min-height: 30px !important; padding: 2px 12px !important; }}
.st-key-theme_toggle button p {{ font-size: 0.75rem !important; }}
/* Shift the floating dataframe toolbar (eye, download, search, fullscreen) above the table so it never overlaps the header */
div[data-testid="stDataFrame"] {{
  margin-top: 2.4rem !important;
  overflow: visible !important;
}}
div[data-testid="stElementToolbar"] {{
  top: -2.2rem !important;
  right: 0px !important;
  opacity: 1 !important;
  background: {card_bg} !important;
  border: 1px solid {card_border} !important;
  border-radius: 8px !important;
  padding: 2px 4px !important;
  z-index: 10 !important;
}}

/* Force Stocks / Sectors / Filters & Table / Cards buttons into a single row on mobile */
@media (max-width: 640px) {{
  div[data-testid="stHorizontalBlock"] {{
    flex-wrap: nowrap !important;
    gap: 0.35rem !important;
  }}
  div[data-testid="stHorizontalBlock"] > div[data-testid="stColumn"] {{
    flex: 1 1 0% !important;
    min-width: 0 !important;
  }}
  div[data-testid="stHorizontalBlock"] button {{
    font-size: 0.82rem !important;
    padding: 0.3rem 0.25rem !important;
  }}
}}

/* Filter checkbox ke lambe naam kate nahi, agli line me aayen */
.stCheckbox label p, .stCheckbox label div {{white-space: normal !important; overflow: visible !important; text-overflow: clip !important;}}
.stCheckbox label {{align-items: flex-start !important;}}
/* Slider card ke andar: barabar jagah, right me scroll ke liye khaali jagah */
.st-key-filter_sliders div[data-testid="stSlider"] {{padding: 0 12% 14px 0;}}

/* Filter group cards: har group ka apna rang */
[class*="st-key-grp_"] details {{background:{card_bg}; border:1px solid {card_border} !important; border-left:5px solid var(--grp) !important; border-radius:12px !important; box-shadow:0 2px 8px rgba(0,0,0,.08);}}
[class*="st-key-grp_"] summary p {{font-weight:700 !important;}}
.st-key-grp_0 {{--grp:#f97316;}}
.st-key-grp_1 {{--grp:#22c55e;}}
.st-key-grp_2 {{--grp:#ec4899;}}
.st-key-grp_3 {{--grp:#6366f1;}}
.st-key-grp_4 {{--grp:#eab308;}}
.st-key-grp_5 {{--grp:#06b6d4;}}
.st-key-grp_6 {{--grp:#ef4444;}}
/* Preset button ke naam poore dikhen */
.stButton > button p, .stButton > button div {{white-space: normal !important; overflow: visible !important; text-overflow: clip !important; line-height: 1.2;}}

.st-key-grp_mc {{--grp:#14b8a6;}}
.st-key-grp_setups {{--grp:#f59e0b;}}
/* 4-card single row grid (works on mobile + desktop) */
.metrics-row {{
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 8px;
  margin: 6px 0 22px 0;
}}
.metric-card {{
  border-radius: 12px;
  padding: 10px 6px;
  text-align: center;
  box-shadow: 0 3px 10px rgba(0,0,0,.12);
}}
.metric-card .m-label {{
  font-size: 11px;
  font-weight: 600;
  color: {m_label_clr};
  margin-bottom: 4px;
  line-height: 1.15;
}}
.metric-card .m-val {{
  font-size: 20px;
  font-weight: 800;
  color: {m_val_clr};
  line-height: 1.1;
}}
.m-blue {{background: {m_blue};}}
.m-green {{background: {m_green};}}
.m-red {{background: {m_red};}}
.m-yellow {{background: {m_yellow};}}

.stock-card, .sm-card {{background:{card_bg}; color:{text}; border:1px solid {card_border}; border-radius:10px; padding:8px 12px; margin-bottom:4px;}}
.stock-card {{margin-bottom:20px; border-left:5px solid #6366f1; box-shadow:0 3px 10px rgba(15,23,42,.08);}}
.badge {{display:inline-block; padding:1px 8px; border-radius:6px; font-size:11px; font-weight:600; margin:3px 5px 0 0;}}
.badge-bo {{background:{"#881337" if DARK else "#ffe4e6"}; color:{"#fecdd3" if DARK else "#be123c"};}}
.badge-pp {{background:{"#1e3a8a" if DARK else "#dbeafe"}; color:{"#bfdbfe" if DARK else "#1d4ed8"};}}
.badge-s2 {{background:{"#581c87" if DARK else "#f3e8ff"}; color:{"#e9d5ff" if DARK else "#7e22ce"};}}
.badge-ema {{background:{"#064e3b" if DARK else "#dcfce7"}; color:{"#a7f3d0" if DARK else "#15803d"};}}
.rs-box {{background:linear-gradient(90deg,#6366f1,#0ea5e9); color:#fff; padding:2px 10px; border-radius:6px; font-weight:700; font-size:13px;}}
#MainMenu {{visibility: hidden;}}
footer {{visibility: hidden;}}
</style>
""", unsafe_allow_html=True)

title_col, theme_col = st.columns([6.5, 1.8])
if DARK:
    title_html = f'<div style="font-size:min(1.75rem,6.4vw);white-space:nowrap;font-weight:900;letter-spacing:0.5px;color:#38bdf8 !important;text-shadow:0 0 12px rgba(56,189,248,0.45);line-height:1.2;margin-top:2px;">{APP_NAME}</div>'
else:
    title_html = f'<div style="font-size:min(1.75rem,6.4vw);white-space:nowrap;font-weight:900;letter-spacing:0.5px;color:#3730a3 !important;text-shadow:0 1px 0 rgba(255,255,255,0.8);line-height:1.2;margin-top:2px;">{APP_NAME}</div>'
if os.path.exists("logo.png"):  # title ke aage logo
    with open("logo.png", "rb") as f:
        logo = base64.b64encode(f.read()).decode()
    title_html = (f'<div style="display:flex;align-items:center;gap:8px">'
                  f'<img src="data:image/png;base64,{logo}" style="height:min(1.8rem,6.6vw);width:min(1.8rem,6.6vw);flex:none">{title_html}</div>')
title_col.markdown(title_html, unsafe_allow_html=True)
if theme_col.button("☀️ Light" if DARK else "🌙 Dark", key="theme_toggle"):
    st.session_state.dark_mode = not DARK
    theme_str = "light" if DARK else "dark"
    st.session_state.theme_save_val = theme_str
    st.query_params["theme"] = theme_str
    st.rerun()
st.caption("All-NSE Technical Breakout • Pro Candlestick Charts • Sector Strength • v4")

# Indices NSE ki daily file se (Sensex Yahoo se)
BROAD_NAMES = [
    "Nifty 50", "Nifty Next 50", "Nifty 100", "Nifty 200", "Nifty 500", "Nifty Total Market",
    "Nifty LargeMidcap 250", "Nifty Midcap 50", "Nifty Midcap 100", "Nifty Midcap 150", "Nifty Midcap Select",
    "Nifty MidSmallcap 400", "Nifty Smallcap 50", "Nifty Smallcap 100", "Nifty Smallcap 250",
    "Nifty Microcap 250", "India VIX",
]
SECTOR_NAMES = [
    "Nifty Bank", "Nifty Private Bank", "Nifty PSU Bank", "Nifty Financial Services", "Nifty Capital Markets",
    "Nifty IT", "Nifty Pharma", "Nifty Healthcare Index", "Nifty Auto", "Nifty EV & New Age Automotive",
    "Nifty Metal", "Nifty Energy", "Nifty Oil & Gas", "Nifty FMCG", "Nifty Consumer Durables",
    "Nifty India Consumption", "Nifty Realty", "Nifty Housing", "Nifty Media", "Nifty Infrastructure",
    "Nifty Commodities", "Nifty Chemicals", "Nifty PSE", "Nifty CPSE", "Nifty MNC", "Nifty Services Sector",
    "Nifty India Defence", "Nifty India Digital", "Nifty India Manufacturing", "Nifty India Tourism",
]
BROAD_INDICES = {**{n: f"NSE:{n}" for n in BROAD_NAMES}, "Sensex": "^BSESN"}
SECTOR_INDICES = {n: f"NSE:{n}" for n in SECTOR_NAMES}
ALL_INDICES = {**BROAD_INDICES, **SECTOR_INDICES}


def download_index_day(day):
    url = f"https://nsearchives.nseindia.com/content/indices/ind_close_all_{day:%d%m%Y}.csv"
    try:
        r = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=15)
        r.raise_for_status()
        df = pd.read_csv(io.StringIO(r.text))
        df.columns = df.columns.str.strip()
        out = pd.DataFrame({"Name": df["Index Name"].astype(str).str.strip()})
        for col, src in (("Open", "Open Index Value"), ("High", "High Index Value"),
                         ("Low", "Low Index Value"), ("Close", "Closing Index Value"), ("Volume", "Volume")):
            out[col] = pd.to_numeric(df[src], errors="coerce")
        out["Date"] = pd.Timestamp(day)
        return out
    except Exception:
        return None


@st.cache_data(ttl=21600, show_spinner="Loading NSE index data (the first time takes a little longer)...")
def load_nse_index_history():
    today = datetime.now(timezone(timedelta(hours=5, minutes=30))).date()
    days = [today - timedelta(days=i) for i in range(400)]
    days = [d for d in days if d.weekday() < 5]
    with ThreadPoolExecutor(max_workers=8) as pool:
        frames = [f for f in pool.map(download_index_day, days) if f is not None]
    if not frames:
        raise ValueError("NSE index data not available")  # khali result cache nahi hoga
    return pd.concat(frames, ignore_index=True)


def nse_index_ohlc(name):
    try:
        data = load_nse_index_history()
    except Exception:
        return pd.DataFrame()
    df = data[data["Name"].str.upper() == name.upper()].dropna(subset=["Close"])
    df = df.set_index("Date").sort_index()[["Open", "High", "Low", "Close", "Volume"]]
    for col in ("Open", "High", "Low"):
        df[col] = df[col].fillna(df["Close"])
    df["Volume"] = df["Volume"].fillna(0)
    return df


def other_indices():
    try:
        names = load_nse_index_history()["Name"].unique()
    except Exception:
        return {}
    used = {n.upper() for n in BROAD_NAMES + SECTOR_NAMES}
    return {n: f"NSE:{n}" for n in sorted(names) if n.upper() not in used}


DEFAULTS = {
    "setup_tab": "All Passed", "near_52w_pct": 100.0, "min_daily_vol": 0.0, "min_turnover": 0.0,
    "min_mcap": 0.0, "max_mcap": 0.0,
    "min_rs_rating": 1, "min_1d_chg": -10.0, "min_1m_ret": -20.0,
    "from_50ma_range": (-15.0, 50.0), "min_gap_pct": -10.0,
    "d_rsi_range": (0.0, 100.0), "w_rsi_range": (0.0, 100.0),
}
FLAGS = {
    "only_ipo": ("IPO Stocks (≤1Y)", "is_ipo"),
    "only_ipo_bo": ("IPO Breakout", "is_ipo_bo"),
    "only_multiyear": ("Multiyear BO (±10%)", "is_multiyear_bo"),
    "only_stage2": ("Stage 2 (Trend)", "is_stage2"),
    "only_pocket_pivot": ("Pocket Pivot", "is_pocket_pivot"),
    "only_above_10ema": ("Above 10 EMA", "above_10"),
    "only_above_21ema": ("Above 21 EMA", "above_21"),
    "only_darvas": ("Darvas Box BO", "is_darvas_bo"),
    "only_fractal": ("Fractal Breakout", "is_fractal_bo"),
    "only_dpivot": ("Crossed D-Pivot", "is_dpivot_cross"),
    "only_ema_cross": ("10/20 EMA Cross", "is_ema_cross_10_20"),
    "only_d_rsi_ma": ("Daily RSI > MA", "d_rsi_above_ma"),
    "only_new": ("New Today", "is_new"),
    "only_vcp": ("VCP (Tight Range)", "is_vcp"),
    "only_tight3": ("3-Day Tight", "is_tight3"),
    "only_inside_bar": ("Inside Bar", "is_inside_bar"),
    "only_nr7": ("NR7 (Narrowest 7D)", "is_nr7"),
    "only_rs_line": ("RS Line New High", "is_rs_line_high"),
    "only_delivery": ("Delivery ≥ 50%", "is_high_delivery"),
}
MA_FLAGS = {"only_ema_stack": "EMA Stack", "only_above_all_ma": "Above All EMAs"}
DEFAULTS.update({k: False for k in [*FLAGS, *MA_FLAGS]})

for k, v in DEFAULTS.items():
    st.session_state[k] = st.session_state.get(k, v)
st.session_state.setdefault("selected_stock", None)
st.session_state.setdefault("setups", [None] * 3)
for k in ("chart_darvas", "chart_pivot"):
    st.session_state[k] = st.session_state.get(k, False)
st.session_state.setdefault("show_filters", False)
st.session_state.setdefault("show_deals", False)
st.session_state.setdefault("card_limit", 40)
st.session_state.setdefault("mode", "Stocks")
st.session_state.setdefault("view_mode", "Table")
st.session_state.sector_pick = st.session_state.get("sector_pick")  # chart se wapas aane par yaad rahe


STORE_JS = """
export default function ({ data, setStateValue }) {
  const KEY = "techno_scanner_filters_v2";
  let stored = "{}";
  try {
    if (data && data.value !== null) localStorage.setItem(KEY, data.value);
    stored = localStorage.getItem(KEY) || "{}";
  } catch (e) {}
  setStateValue("stored", stored);
}
"""


def persist(changes, replace=False):
    """Browser me save hone wale JSON ko badalta hai."""
    try:
        data = {} if replace else json.loads(st.session_state.get("saved_json") or "{}")
    except ValueError:
        data = {}
    data.update(changes)
    data["_setups"] = st.session_state.setups
    st.session_state.saved_json = json.dumps(data)


def apply_values(values):
    for k, v in values.items():
        if k in DEFAULTS:
            st.session_state[k] = tuple(v) if isinstance(DEFAULTS[k], tuple) else v


def save_setup(i):
    name = st.session_state.get(f"setup_name_{i}", "").strip() or f"Setup {i + 1}"
    st.session_state.setups[i] = {"name": name, "data": {k: st.session_state[k] for k in DEFAULTS}}
    persist({})
    st.session_state.flash = f"✅ {name} saved"


def load_setup(i):
    apply_values({**DEFAULTS, **st.session_state.setups[i]["data"]})


def delete_setup(i):
    st.session_state.setups[i] = None
    persist({})


def render_setups():
    with st.expander("⭐ My Setups (save up to 3)"):
        for i, setup in enumerate(st.session_state.setups):
            st.markdown(f"**{i + 1}. {setup['name'] if setup else 'Empty'}**")
            st.text_input("Name", key=f"setup_name_{i}", placeholder="Setup name", label_visibility="collapsed")
            st.button("💾 Save current filters here", key=f"setup_save_{i}", use_container_width=True,
                      on_click=save_setup, args=(i,))
            if setup:
                st.button(f"▶️ Apply {setup['name']}", key=f"setup_load_{i}", type="primary",
                          use_container_width=True, on_click=load_setup, args=(i,))
                st.button("🗑️ Delete", key=f"setup_del_{i}", use_container_width=True,
                          on_click=delete_setup, args=(i,))


def save_filters():
    persist({k: st.session_state[k] for k in DEFAULTS}, replace=True)
    st.session_state.flash = "✅ Filters saved (they stay until you reset them)"


KEEP_ON_RESET = ("min_mcap", "max_mcap")  # market cap sirf user khud badle


def reset_filters():
    st.session_state.update({k: v for k, v in DEFAULTS.items() if k not in KEEP_ON_RESET})
    persist({k: st.session_state[k] for k in KEEP_ON_RESET}, replace=True)
    st.session_state.flash = "🔄 Filters reset"


def sync_saved_filters():
    # Browser localStorage: har user ke filters alag
    if not hasattr(st.components, "v2"):
        return
    store = st.components.v2.component("filter_store", js=STORE_JS)
    result = store(key="filter_store", data={"value": st.session_state.get("saved_json")},
                   on_stored_change=lambda: None)
    if result.stored is None or st.session_state.get("filters_loaded"):
        return
    st.session_state.filters_loaded = True
    try:
        stored = json.loads(result.stored)
        apply_values(stored)
        st.session_state.setups = (stored.get("_setups") or [None] * 3)[:3]
        st.session_state.saved_json = result.stored
    except (ValueError, TypeError, AttributeError):
        pass


sync_saved_filters()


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
    try:
        return download_nse_master()
    except Exception:
        return pd.DataFrame(columns=["SYMBOL", "NAME OF COMPANY", "LABEL"])


def compute_rsi(series, period=14):
    d = series.diff()
    gain = d.clip(lower=0).ewm(alpha=1 / period, min_periods=period, adjust=False).mean()
    loss = (-d.clip(upper=0)).ewm(alpha=1 / period, min_periods=period, adjust=False).mean()
    return 100 - 100 / (1 + gain / loss)


@st.cache_data(ttl=1800)
def fetch_index_table(indices_dict):
    rows = []
    for name, ticker in indices_dict.items():
        try:
            close = (nse_index_ohlc(ticker[4:]) if ticker.startswith("NSE:")
                     else yf.Ticker(ticker).history(period="1y"))["Close"].dropna()
            if len(close) < 10:
                continue
            cmp = float(close.iloc[-1])
            ret = {n: round((cmp / float(close.iloc[-i]) - 1) * 100, 2) if len(close) >= i else 0.0
                   for n, i in (("1D (%)", 2), ("1W (%)", 6), ("1M (%)", 22), ("3M (%)", 64))}
            ret["6M (%)"] = round((cmp / float(close.iloc[-127]) - 1) * 100, 2) if len(close) >= 127 else np.nan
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
    # Score 1-30: 30 = us period me sabse tez, 1 = sabse kamzor
    for months in ("1M", "3M", "6M"):
        rank = df[f"{months} (%)"].rank(pct=True)
        df[f"{months} Score"] = np.ceil(rank * 30).astype("Int64")
    df["Total Score"] = df["1M Score"] + df["3M Score"] + df["6M Score"]
    return df.sort_values("RS (100)", ascending=False).reset_index(drop=True)


@st.cache_data(ttl=900)
def download_chart(symbol, interval):
    period = {"1d": "2y", "1wk": "5y", "1mo": "max"}[interval]
    if symbol.startswith("NSE:"):
        df = nse_index_ohlc(symbol[4:])
        if interval != "1d" and not df.empty:
            df = df.resample("W-FRI" if interval == "1wk" else "MS").agg(
                {"Open": "first", "High": "max", "Low": "min", "Close": "last", "Volume": "sum"}).dropna()
    else:
        ticker = symbol if (symbol.startswith("^") or symbol.endswith(".NS")) else f"{symbol}.NS"
        df = yf.Ticker(ticker).history(period=period, interval=interval).dropna()
    if df.empty:
        raise ValueError("no data")
    c = df["Close"]
    df["EMA10"] = c.ewm(span=10, adjust=False).mean()
    df["EMA20"] = c.ewm(span=20, adjust=False).mean()
    df["EMA50"] = c.ewm(span=50, adjust=False).mean()
    df["EMA100"] = c.ewm(span=100, adjust=False).mean()
    df["EMA200"] = c.ewm(span=200, adjust=False).mean()
    df["VOL_MA"] = df["Volume"].rolling(20).mean()
    df["RSI"] = compute_rsi(c)
    df["RSI_MA"] = df["RSI"].rolling(14).mean()

    # Relative Strength (RS Line) vs Nifty 50 (^NSEI)
    try:
        bench = yf.Ticker("^NSEI").history(period=period, interval="1d")["Close"].dropna()
        bench.index = bench.index.tz_localize(None).normalize()
        s_close = c.copy()
        if s_close.index.tz is not None:
            s_close.index = s_close.index.tz_localize(None)
        s_close.index = s_close.index.normalize()
        aligned = bench.reindex(s_close.index).ffill()
        rs_raw = (s_close / aligned) * 100.0
        # Re-index safely to original df index
        rs_raw.index = df.index
        df["RS_LINE"] = rs_raw
        df["RS_MA"] = rs_raw.rolling(50).mean()
    except Exception:
        df["RS_LINE"] = np.nan
        df["RS_MA"] = np.nan
    return df


def fetch_chart(symbol, interval):
    try:
        return download_chart(symbol, interval)
    except Exception:
        return pd.DataFrame()


@st.cache_data(ttl=86400)
def fetch_fundamentals(symbol):
    """Safely fetch fundamental metrics on-demand for a single stock (24h cached)."""
    try:
        info = yf.Ticker(f"{symbol}.NS").info or {}
        if not info or info.get("regularMarketPrice") is None and info.get("marketCap") is None:
            return None

        def fmt_cr(val):
            if val is None or (isinstance(val, float) and np.isnan(val)):
                return "N/A"
            return f"₹{val / 1e7:,.0f} Cr"

        def fmt_pct(val):
            if val is None or (isinstance(val, float) and np.isnan(val)):
                return "N/A"
            return f"{val * 100:.1f}%"

        def fmt_num(val, suffix=""):
            if val is None or (isinstance(val, float) and np.isnan(val)):
                return "N/A"
            return f"{val:.2f}{suffix}"

        return {
            "Sector": info.get("sector") or "N/A",
            "Industry": info.get("industry") or "N/A",
            "Market Cap": fmt_cr(info.get("marketCap")),
            "P/E (TTM)": fmt_num(info.get("trailingPE")),
            "Forward P/E": fmt_num(info.get("forwardPE")),
            "P/B Ratio": fmt_num(info.get("priceToBook")),
            "ROE": fmt_pct(info.get("returnOnEquity")),
            "Debt/Equity": fmt_num(None if info.get("debtToEquity") is None else info["debtToEquity"] / 100),
            "Rev Growth (YoY)": fmt_pct(info.get("revenueGrowth")),
            "Profit Growth (YoY)": fmt_pct(info.get("earningsGrowth")),
            "OPM (Margin)": fmt_pct(info.get("operatingMargins")),
            "Div Yield": fmt_num(info.get("dividendYield"), "%"),
        }
    except Exception:
        return None


@st.cache_data(ttl=300)
def load_latest_scan():
    try:
        with open("latest_scan.json", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


CHART_HTML = """
<style>body{margin:0;background:__BG__;font:12px sans-serif;color:__TEXT__}
button{padding:6px 14px;border:1px solid __BTN_BORDER__;background:__BTN_BG__;color:__TEXT__;border-radius:6px}
#bar{display:flex;gap:6px;margin-bottom:4px}#info{min-height:30px;color:__SUB__}
#price,#rsi,#rs{touch-action:pan-y}</style>
<div id="bar"><button id="in">＋</button><button id="out">－</button><button id="reset">Reset</button></div>
<div id="info"></div><div id="price"></div>
<div style="display:flex;gap:14px;align-items:center;font-size:12px;font-weight:600;padding:4px 2px 2px 2px;color:__TEXT__;">
  <span><span style="display:inline-block;width:12px;height:3px;background:#2563eb;vertical-align:middle;margin-right:4px;border-radius:2px;"></span>RSI (14)</span>
  <span><span style="display:inline-block;width:12px;height:3px;background:#f59e0b;vertical-align:middle;margin-right:4px;border-radius:2px;"></span>Avg (14 MA)</span>
  <span style="color:__SUB__;font-weight:500;">— Levels: 60 / 40</span>
</div>
<div id="rsi"></div>
<div style="display:flex;gap:14px;align-items:center;font-size:12px;font-weight:600;padding:6px 2px 2px 2px;color:__TEXT__;">
  <span><span style="display:inline-block;width:12px;height:3px;background:#7c3aed;vertical-align:middle;margin-right:4px;border-radius:2px;"></span>RS Line (vs Nifty 50)</span>
  <span><span style="display:inline-block;width:12px;height:3px;background:#94a3b8;vertical-align:middle;margin-right:4px;border-radius:2px;"></span>RS 50 MA</span>
</div>
<div id="rs"></div>
<script src="https://cdn.jsdelivr.net/npm/lightweight-charts@4.2.0/dist/lightweight-charts.standalone.production.js"></script>
<script>
const D = __DATA__, N = D.candles.length;
const make = (id, height) => LightweightCharts.createChart(document.getElementById(id), {
  height, autoSize: false, width: document.body.clientWidth,
  layout: {background: {color: '__BG__'}, textColor: '__TEXT__'},
  grid: {vertLines: {color: '__GRID__'}, horzLines: {color: '__GRID__'}},
  rightPriceScale: {minimumWidth: 70}, crosshair: {mode: 0},
  handleScroll: {vertTouchDrag: false}, handleScale: {pinch: true, mouseWheel: true}});
const price = make('price', 400), rsi = make('rsi', 130), rs = make('rs', 130);
const candles = price.addCandlestickSeries({upColor: '#16a34a', downColor: '#dc2626', borderVisible: false,
  wickUpColor: '#16a34a', wickDownColor: '#dc2626'});
candles.setData(D.candles);
const vol = price.addHistogramSeries({priceScaleId: 'vol', priceFormat: {type: 'volume'}, lastValueVisible: false, priceLineVisible: false});
vol.setData(D.volume);
price.priceScale('vol').applyOptions({scaleMargins: {top: 0.82, bottom: 0}});
candles.priceScale().applyOptions({scaleMargins: {top: 0.05, bottom: 0.2}});
const line = (chart, l) => chart.addLineSeries({color: l.color, lineWidth: 2, title: D.labels ? l.name : '',
  lastValueVisible: D.labels, priceLineVisible: false}).setData(l.data);
D.mas.forEach(l => line(price, l));
(D.levels || []).forEach(lv => candles.createPriceLine({
  price: lv.price, color: lv.color, lineWidth: 1, lineStyle: 2,
  axisLabelVisible: D.labels, title: D.labels ? lv.title : ''
}));
D.rsi.forEach((l, idx) => {
  const s = rsi.addLineSeries({color: l.color, lineWidth: 2, title: l.name, priceLineVisible: false});
  s.setData(l.data);
  if (idx === 0) {
    s.createPriceLine({price: 60, color: '#16a34a', lineWidth: 1, lineStyle: 2, axisLabelVisible: true, title: '60'});
    s.createPriceLine({price: 40, color: '#dc2626', lineWidth: 1, lineStyle: 2, axisLabelVisible: true, title: '40'});
  }
});
if (D.rs && D.rs.length) {
  D.rs.forEach(l => rs.addLineSeries({color: l.color, lineWidth: l.width || 2, title: l.name, priceLineVisible: false}).setData(l.data));
}
let syncing = false;
const allCharts = [price, rsi, rs];
allCharts.forEach(src => src.timeScale().subscribeVisibleLogicalRangeChange(r => {
  if (syncing || !r) return;
  syncing = true;
  allCharts.forEach(dst => { if (dst !== src) dst.timeScale().setVisibleLogicalRange(r); });
  syncing = false;
}));
const reset = () => price.timeScale().setVisibleLogicalRange({from: N - D.bars, to: N + 2});
const zoom = f => { const r = price.timeScale().getVisibleLogicalRange();
  price.timeScale().setVisibleLogicalRange({from: r.to - (r.to - r.from) * f, to: r.to}); };
document.getElementById('in').onclick = () => zoom(0.7);
document.getElementById('out').onclick = () => zoom(1.4);
document.getElementById('reset').onclick = reset;
const show = i => { const c = D.candles[i];
  if (c) document.getElementById('info').textContent =
    `${c.time}  O ${c.open}  H ${c.high}  L ${c.low}  C ${c.close}  Vol ${(D.volume[i].value/1e5).toFixed(2)} L`; };
price.subscribeCrosshairMove(p => show(p.time ? D.candles.findIndex(c => c.time === p.time) : N - 1));
show(N - 1); reset();
window.onresize = () => [price, rsi, rs].forEach(c => c.applyOptions({width: document.body.clientWidth}));
</script>
"""


def darvas_box(df):
    """Aakhri Darvas box: top 3 bar tak nahi toota, phir bottom 3 bar tak nahi toota."""
    high, low = df["High"].tolist(), df["Low"].tolist()
    for t in range(len(high) - 4, 2, -1):
        if high[t] >= max(high[t - 3:t]) and high[t] >= max(high[t + 1:t + 4]):
            for b in range(t + 1, len(low) - 3):
                if low[b] <= min(low[t + 1:b + 1]) and low[b] <= min(low[b + 1:b + 4]):
                    return high[t], low[b]
    return None


def extra_chart_levels(df, darvas, pivot):
    levels = []
    box = darvas_box(df) if darvas else None
    if box:
        levels += [{"price": round(float(box[0]), 2), "color": "#f59e0b", "title": "Darvas Top"},
                   {"price": round(float(box[1]), 2), "color": "#f59e0b", "title": "Darvas Bottom"}]
    if pivot and len(df) > 1:
        h, l, c = (float(df[x].iloc[-2]) for x in ("High", "Low", "Close"))
        p = (h + l + c) / 3
        for title, price, color in (("Pivot", p, "#8b5cf6"), ("R1", 2 * p - l, "#16a34a"), ("S1", 2 * p - h, "#dc2626"),
                                    ("R2", p + h - l, "#16a34a"), ("S2", p - h + l, "#dc2626")):
            levels.append({"price": round(price, 2), "color": color, "title": title})
    return levels


def draw_chart(df, mas, bars, extra_levels=()):
    days = [d.strftime("%Y-%m-%d") for d in df.index]

    def series(column):
        return [{"time": t} if pd.isna(v) else {"time": t, "value": round(float(v), 2)}
                for t, v in zip(days, df[column])]

    data = {
        "bars": bars,
        "candles": [{"time": t, "open": round(float(o), 2), "high": round(float(h), 2),
                     "low": round(float(l), 2), "close": round(float(c), 2)}
                    for t, o, h, l, c in zip(days, df["Open"], df["High"], df["Low"], df["Close"])],
        "volume": [{"time": t, "value": float(v), "color": "#86efac" if c >= o else "#fca5a5"}
                   for t, v, o, c in zip(days, df["Volume"], df["Open"], df["Close"])],
        "mas": [{"name": name, "color": color, "data": series(col)} for col, name, color in mas],
        "levels": [
            {"price": round(float(df["High"].tail(252).max()), 2), "color": "#dc2626", "title": "52W High"},
            {"price": round(float(df["High"].iloc[-21:-1].max()), 2), "color": "#2563eb", "title": "20D High"},
            {"price": round(float(df["Low"].iloc[-21:-1].min()), 2), "color": "#64748b", "title": "20D Low"},
        ] + list(extra_levels),
        "rsi": [{"name": "RSI", "color": "#2563eb", "data": series("RSI")},
                {"name": "Avg", "color": "#f59e0b", "data": series("RSI_MA")}],
        "rs": [{"name": "RS", "color": "#7c3aed", "width": 2, "data": series("RS_LINE")},
               {"name": "50MA", "color": "#94a3b8", "width": 1, "data": series("RS_MA")}],
    }
    c_bg = "#0f172a" if DARK else "#ffffff"
    c_text = "#f8fafc" if DARK else "#0f172a"
    c_sub = "#94a3b8" if DARK else "#475569"
    c_grid = "#1e293b" if DARK else "#f1f5f9"
    c_btn_bg = "#1e293b" if DARK else "#ffffff"
    c_btn_border = "#475569" if DARK else "#cbd5e1"
    html = (CHART_HTML
            .replace("__DATA__", json.dumps({**data, "labels": st.session_state.get("chart_labels", False)}))
            .replace("__BG__", c_bg)
            .replace("__TEXT__", c_text)
            .replace("__SUB__", c_sub)
            .replace("__GRID__", c_grid)
            .replace("__BTN_BG__", c_btn_bg)
            .replace("__BTN_BORDER__", c_btn_border))
    if hasattr(st, "iframe"):
        st.iframe(html, height=810)
    else:
        components.html(html, height=810)


def render_stock_detail(sym):
    st.button("⬅️ Back to Scanner", on_click=open_stock, args=(None,))
    with st.spinner(f"{sym} chart is loading..."):
        daily, weekly = fetch_chart(sym, "1d"), fetch_chart(sym, "1wk")
    if daily.empty:
        st.error(f"**{sym}**: data not available. Please try again later.")
        return

    inv_idx = {v: k for k, v in ALL_INDICES.items()}
    is_index = sym in inv_idx or sym.startswith("NSE:")
    display_sym = inv_idx.get(sym, sym.replace("NSE:", "")) if is_index else sym
    name = nse_master.loc[nse_master["SYMBOL"] == sym, "NAME OF COMPANY"] if not is_index else pd.Series([f"NSE/BSE Index • {display_sym}"])
    cmp = float(daily["Close"].iloc[-1])
    prev = float(daily["Close"].iloc[-2]) if len(daily) > 1 else cmp
    chg = (cmp / prev - 1) * 100
    from_high = (cmp / float(daily["High"].tail(252).max()) - 1) * 100
    w_rsi = weekly["RSI"].iloc[-1] if not weekly.empty else np.nan
    color = "#15803d" if chg >= 0 else "#dc2626"
    price_prefix = "" if is_index else "₹"
    st.markdown(f"""
    <div class="sm-card">
      <b style="font-size:22px">{display_sym}</b> &nbsp; <b style="font-size:19px">{price_prefix}{cmp:,.2f}</b>
      <b style="color:{color}">{chg:+.2f}%</b>
      <div style="font-size:13px;color:{subtext}">{name.iloc[0] if not name.empty else display_sym}</div>
      <div style="font-size:13px">D RSI <b>{daily['RSI'].iloc[-1]:.1f}</b> • W RSI <b>{w_rsi:.1f}</b> • 52W High <b>{from_high:.1f}%</b></div>
    </div>""", unsafe_allow_html=True)

    # Row 1: Compact pill-style Timeframe & Range in clean horizontal rows
    st.session_state.setdefault("chart_tf", "Day")
    st.session_state.setdefault("chart_rng", "6M")

    tf_lbl, tf_c1, tf_c2, tf_c3 = st.columns([1.4, 1, 1, 1])
    tf_lbl.markdown(f"<div style='font-size:13px;font-weight:700;color:{subtext};padding-top:8px;'>Timeframe:</div>", unsafe_allow_html=True)
    for col, opt in zip((tf_c1, tf_c2, tf_c3), ["Day", "Week", "Month"]):
        if col.button(opt, key=f"tf_{opt}", use_container_width=True,
                      type="primary" if st.session_state.chart_tf == opt else "secondary"):
            st.session_state.chart_tf = opt
            st.rerun()

    rng_lbl, r_c1, r_c2, r_c3, r_c4 = st.columns([1.4, 0.85, 0.85, 0.85, 0.85])
    rng_lbl.markdown(f"<div style='font-size:13px;font-weight:700;color:{subtext};padding-top:8px;'>Range:</div>", unsafe_allow_html=True)
    for col, opt in zip((r_c1, r_c2, r_c3, r_c4), ["6M", "1Y", "2Y", "All"]):
        if col.button(opt, key=f"rng_{opt}", use_container_width=True,
                      type="primary" if st.session_state.chart_rng == opt else "secondary"):
            st.session_state.chart_rng = opt
            st.rerun()

    tf = st.session_state.chart_tf
    rng = st.session_state.chart_rng
    unit = {"Day": "D", "Week": "W", "Month": "M"}[tf]

    # Row 2: Merged EMA color dots + toggle checkboxes (no duplicate legend)
    mas = [
        ("EMA10", "10", "#f59e0b" if DARK else "#d97706", "🟠"),
        ("EMA20", "20", "#22c55e" if DARK else "#16a34a", "🟢"),   # Green
        ("EMA50", "50", "#ef4444" if DARK else "#dc2626", "🔴"),   # Red
        ("EMA100", "100", "#3b82f6" if DARK else "#2563eb", "🔵"), # Blue
        ("EMA200", "200", "#f8fafc" if DARK else "#111827", "⚪" if DARK else "⚫"), # White in Dark / Black in Light
    ]
    ema_cols = [*st.columns(3), *st.columns(3)[:2]]  # do line: mobile par 100 aur 200 kat rahe the
    shown = [
        col.checkbox(f"{dot} {label}", value=True, key=f"chk_{col_name}")
        for col, (col_name, label, _, dot) in zip(ema_cols, mas)
    ]

    df = daily if tf == "Day" else weekly if tf == "Week" else fetch_chart(sym, "1mo")
    if df.empty:
        st.warning("No data for this timeframe.")
        return
    per_year = {"Day": 252, "Week": 52, "Month": 12}[tf]
    bars = min(len(df), {"6M": per_year // 2, "1Y": per_year, "2Y": per_year * 2, "All": len(df)}[rng])
    st.toggle("Price Labels", key="chart_labels")
    t1, t2 = st.columns(2)
    t1.toggle("Darvas Box", key="chart_darvas")
    t2.toggle("Pivot Levels", key="chart_pivot")
    draw_chart(df, [(col, label + unit, clr) for on, (col, label, clr, _) in zip(shown, mas) if on], bars, extra_chart_levels(df, st.session_state.chart_darvas, st.session_state.chart_pivot))
    if not is_index:
        tv_sym = sym.replace("&", "_").replace("-", "_")
        st.caption(f"[Open in TradingView ↗](https://www.tradingview.com/chart/?symbol=NSE%3A{tv_sym})")

    with st.expander("🧮 Position Size Calculator"):
        pc1, pc2, pc3, pc4 = st.columns(4)
        cap = pc1.number_input("Capital (₹)", value=100000, step=10000, key="calc_cap")
        risk_pct = pc2.number_input("Risk (%)", value=1.0, step=0.25, key="calc_risk")
        entry = pc3.number_input("Entry (₹)", value=round(cmp, 2), step=1.0, key="calc_entry")
        sl = pc4.number_input("Stop Loss (₹)", value=round(cmp * 0.95, 2), step=1.0, key="calc_sl")
        risk_per_share = entry - sl
        if risk_per_share > 0:
            risk_amt = cap * (risk_pct / 100)
            qty = int(risk_amt // risk_per_share)
            st.success(f"Qty: **{qty}** • Position: **₹{qty * entry:,.0f}** • Max Risk: **₹{qty * risk_per_share:,.0f}**")
        else:
            st.warning("Stop Loss must be below Entry.")

    # On-demand Fundamental Snapshot Button (prevents slowing down chart load or crashing)
    if not is_index:
        st.session_state.setdefault("show_fund_for", None)
        btn_label = "✖️ Hide Fundamentals" if st.session_state.show_fund_for == sym else "📊 Load Fundamentals"
        if st.button(btn_label, key=f"fund_btn_{sym}", use_container_width=True):
            st.session_state.show_fund_for = None if st.session_state.show_fund_for == sym else sym
            st.rerun()

        if st.session_state.show_fund_for == sym:
            with st.spinner(f"{sym}: loading fundamental data..."):
                fdata = fetch_fundamentals(sym)
            if not fdata:
                st.warning("Fundamental data for this stock is not available on Yahoo Finance right now.")
            else:
                st.markdown(f"""
                <div class="sm-card" style="margin-top:6px;">
                  <div style="font-size:13px;color:{subtext};margin-bottom:6px;">
                    <b>Sector:</b> {fdata['Sector']} &nbsp;•&nbsp; <b>Industry:</b> {fdata['Industry']}
                  </div>
                  <div style="display:grid;grid-template-columns:repeat(3,1fr);gap:8px;">
                    <div><div style="font-size:11px;color:{subtext};">Market Cap</div><div style="font-size:14px;font-weight:700;">{fdata['Market Cap']}</div></div>
                    <div><div style="font-size:11px;color:{subtext};">P/E (TTM)</div><div style="font-size:14px;font-weight:700;">{fdata['P/E (TTM)']}</div></div>
                    <div><div style="font-size:11px;color:{subtext};">P/B Ratio</div><div style="font-size:14px;font-weight:700;">{fdata['P/B Ratio']}</div></div>
                    <div><div style="font-size:11px;color:{subtext};">ROE</div><div style="font-size:14px;font-weight:700;">{fdata['ROE']}</div></div>
                    <div><div style="font-size:11px;color:{subtext};">Debt/Equity</div><div style="font-size:14px;font-weight:700;">{fdata['Debt/Equity']}</div></div>
                    <div><div style="font-size:11px;color:{subtext};">OPM</div><div style="font-size:14px;font-weight:700;">{fdata['OPM (Margin)']}</div></div>
                    <div><div style="font-size:11px;color:{subtext};">Rev Growth</div><div style="font-size:14px;font-weight:700;">{fdata['Rev Growth (YoY)']}</div></div>
                    <div><div style="font-size:11px;color:{subtext};">Profit Growth</div><div style="font-size:14px;font-weight:700;">{fdata['Profit Growth (YoY)']}</div></div>
                    <div><div style="font-size:11px;color:{subtext};">Div Yield</div><div style="font-size:14px;font-weight:700;">{fdata['Div Yield']}</div></div>
                  </div>
                </div>
                """, unsafe_allow_html=True)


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
            print(f"FII/DII ({host}): {e}")
    return None


@st.cache_data(ttl=1800)
def fetch_fii_dii_live():
    return get_fii_dii()


FLOW_COLS = ["DII Buy", "FII Buy", "DII Sell", "FII Sell", "DII Net", "FII Net"]
FII_DII_FILE = "fii_dii_history.csv"  # source: mcapital.in/fii-dii


@st.cache_data(ttl=3600)
def load_fii_dii_file():
    try:
        df = pd.read_csv(FII_DII_FILE, dtype={"Period": str})
    except (OSError, ValueError):
        df = pd.DataFrame(columns=["Level", "Period"] + FLOW_COLS)
    return df


def group_fii_dii(daily, past, view):
    """Daily/Weekly din se banta hai; Monthly/Yearly file se + file ke baad ke din."""
    freq = {"Daily": "D", "Weekly": "W", "Monthly": "M", "Yearly": "Y"}[view]
    dates = pd.to_datetime(daily["date"])
    if view in ("Daily", "Weekly"):
        out = daily.groupby(dates.dt.to_period(freq))[FLOW_COLS].sum()
    else:
        base = past[past["Level"] == freq]
        base = base.set_index(pd.PeriodIndex(base["Period"], freq=freq))[FLOW_COLS]
        last = past.loc[past["Level"] == "D", "Period"].max()
        new = daily[daily["date"] > last] if isinstance(last, str) else daily
        added = new.groupby(pd.to_datetime(new["date"]).dt.to_period(freq))[FLOW_COLS].sum()
        out = pd.concat([base, added]).astype(float)
        out = out.groupby(level=0).sum()
        out = out[[p.year >= 2018 for p in out.index]]
    out = out.sort_index(ascending=False)
    if view == "Weekly":
        label = [f"{p.start_time:%d %b} – {p.end_time:%d %b %y}" for p in out.index]
    else:
        fmt = {"Daily": "%d %b %Y", "Monthly": "%b %Y", "Yearly": "%Y"}[view]
        label = [p.start_time.strftime(fmt) for p in out.index]
    days = daily.groupby(dates.dt.to_period(freq)).size()
    out.insert(0, "Date", label)
    if view == "Weekly":
        out["Days"] = days.reindex(out.index)
    return out.reset_index(drop=True)


def render_institutional():
    st.subheader("🏦 FII / DII Activity (Cash, ₹ Cr)")
    past = load_fii_dii_file()
    if past.empty:
        st.warning("`fii_dii_history.csv` not found. Upload it to GitHub next to app.py.")
    rows = {r["Period"]: {**r, "date": r["Period"]} for r in past[past["Level"] == "D"].to_dict("records")}
    rows.update({r["date"]: r for r in (load_latest_scan() or {}).get("fii_dii", [])})
    live = fetch_fii_dii_live()
    if live:
        rows[live["date"]] = live
    if not rows:
        st.info("FII/DII data not available. NSE may be blocking the cloud server.")
        return
    df = pd.DataFrame([rows[d] for d in sorted(rows, reverse=True)])
    last = df.iloc[0]
    st.markdown(latest_day_card(last), unsafe_allow_html=True)
    lines = []
    for who, name in (("FII", "FIIs (foreign investors)"), ("DII", "DIIs (Indian institutions)")):
        net = last[f"{who} Net"]
        word = "bought" if net >= 0 else "sold"
        other = "sold" if net >= 0 else "bought"
        lines.append(f"- **{name}** {word} ₹{abs(net):,.0f} Cr more than they {other}.")
    st.markdown("\n".join(lines))
    st.caption("How to read the table: Buy = value of shares bought, Sell = value of shares sold, "
               "Net = Buy minus Sell. Green (+) means net buying, red (−) means net selling. "
               "All figures are in ₹ crore; L means lakh (1L = ₹1,00,000 Cr).")
    view = st.radio("View", ["Daily", "Weekly", "Monthly", "Yearly"], horizontal=True,
                    key="fii_view", label_visibility="collapsed")
    table = group_fii_dii(df, past, view).rename(columns={"DII Net": "Net DII", "FII Net": "Net FII"})
    st.markdown(flow_table(table), unsafe_allow_html=True)
    st.caption("Data: [mcapital.in](https://mcapital.in/fii-dii) (history) and NSE (latest day).")


def short_cr(v, sign=False):
    """Phone screen ke liye chhota number: 1 lakh se upar 'L' me."""
    plus = "+" if sign else ""
    if abs(v) >= 100000:
        return f"{v / 100000:{plus}.2f}L"
    return f"{v:{plus},.0f}"


def net_color(v):
    return "#22c55e" if v >= 0 else "#ef4444"


def latest_day_card(last):
    cell = "padding:8px 4px;text-align:right;border:none;"
    body = ""
    for who in ("FII", "DII"):
        net = last[f"{who} Net"]
        body += (f"<tr><td style='{cell}text-align:left;font-weight:700'>{who}</td>"
                 f"<td style='{cell}'>{last[f'{who} Buy']:,.0f}</td>"
                 f"<td style='{cell}'>{last[f'{who} Sell']:,.0f}</td>"
                 f"<td style='{cell}color:{net_color(net)};font-weight:700'>{net:+,.0f}</td></tr>")
    head = "".join(f"<th style='{cell}opacity:0.7'>{h}</th>" for h in ("Buy", "Sell", "Net"))
    return ("<div style='border:2px solid #6366f1;border-radius:12px;padding:10px;margin-bottom:12px'>"
            f"<div style='font-weight:700'>📅 Latest: {pd.to_datetime(last['date']):%d %b %Y} (₹ Cr)</div>"
            "<table style='width:100%;border:none;border-collapse:collapse;font-size:14px;margin:0'>"
            f"<tr><th style='{cell}'></th>{head}</tr>{body}</table></div>")


def flow_table(table):
    """Saare 7 column phone ki width me, bina side scroll ke."""
    cols = ["Date", "DII Buy", "FII Buy", "DII Sell", "FII Sell", "Net DII", "Net FII"]
    cell = "padding:6px 2px;border:1px solid rgba(148,163,184,0.35);overflow-wrap:anywhere;"
    bg = "#1e293b" if DARK else "#f1f5f9"
    head = "".join(f"<th style='{cell}position:sticky;top:0;background:{bg}'>{c}</th>" for c in cols)
    body = ""
    for _, row in table.iterrows():
        tds = f"<td style='{cell}'>{row['Date']}</td>"
        for c in cols[1:]:
            net = c.startswith("Net")
            style = f"color:{net_color(row[c])};font-weight:700;" if net else ""
            tds += f"<td style='{cell}text-align:right;{style}'>{short_cr(row[c], net)}</td>"
        body += f"<tr>{tds}</tr>"
    return ("<div style='max-height:430px;overflow-y:auto'>"
            "<table style='width:100%;table-layout:fixed;border-collapse:collapse;font-size:11px;margin:0'>"
            f"<tr>{head}</tr>{body}</table></div>")


def render_deals():
    st.button("⬅️ Back to Sectors", on_click=lambda: st.session_state.update(show_deals=False))
    st.subheader("🤝 Bulk / Block Deals")
    payload = load_latest_scan() or {}
    deals = payload.get("deals")
    if deals:
        st.caption(f"Updated: {payload.get('updated_at', '')}")
        st.dataframe(pd.DataFrame(deals), use_container_width=True, hide_index=True)
    else:
        st.info("No deals data in this scan.")


def render_breadth():
    payload = load_latest_scan() or {}
    b = payload.get("breadth")
    if not b or not b.get("total"):
        st.info("Run the scan again with the new auto_scan.py to see market breadth.")
        return
    total = b["total"]
    pct = {k: v / total * 100 for k, v in b.items() if k != "total"}
    moved = b["advance"] + b["decline"]
    extremes = b["new_high"] + b["new_low"]
    parts = [pct["dma20"], pct["dma50"], pct["dma200"],
             b["advance"] / moved * 100 if moved else 50,
             b["new_high"] / extremes * 100 if extremes else 50]
    score = round(sum(parts) / len(parts))
    zones = [(0, 25, "😱 Extreme Fear", "#fca5a5"), (25, 45, "😟 Fear", "#fdba74"),
             (45, 55, "😐 Neutral", "#fde68a"), (55, 75, "🙂 Greed", "#bbf7d0"),
             (75, 100, "🤑 Extreme Greed", "#4ade80")]
    mood = next(name for lo, hi, name, _ in zones if score < hi or hi == 100)

    st.markdown(f'<div style="font-size:18px;font-weight:800">Fear & Greed: {mood}</div>', unsafe_allow_html=True)
    gauge_txt = "#f8fafc" if DARK else "#0f172a"
    gauge_bar = "#38bdf8" if DARK else "#312e81"
    gauge = go.Figure(go.Indicator(
        mode="gauge+number",
        value=score,
        number={"font": {"color": gauge_txt, "size": 48}},
        gauge={
            "axis": {"range": [0, 100], "tickfont": {"color": gauge_txt, "size": 12}, "tickcolor": gauge_txt},
            "bar": {"color": gauge_bar, "thickness": 0.25},
            "steps": [{"range": [lo, hi], "color": color} for lo, hi, _, color in zones],
        },
    ))
    gauge.update_layout(
        height=190,
        margin=dict(l=30, r=30, t=25, b=0),
        paper_bgcolor="rgba(0,0,0,0)",
        font={"color": gauge_txt},
    )
    st.plotly_chart(gauge, use_container_width=True, config={"staticPlot": True})
    st.caption("0 = Extreme Fear, 100 = Extreme Greed. Average of: % stocks above 20, 50 and 200 DMA, "
               "share of advancing stocks, and share of 52W highs (vs lows).")
    st.caption(f"This is the app's own indicator. Scan: {payload.get('updated_at', '')}")

    st.markdown('<div style="font-size:18px;font-weight:800;margin:8px 0">📊 Market Breadth</div>', unsafe_allow_html=True)
    past = payload.get("history", [])
    prev = past[-2] if len(past) > 1 else {}  # aakhri entry aaj ki hai, usse pehle wali pichhla din
    cards = []
    for n in (20, 50, 100, 200):
        above = b[f"dma{n}"]
        share = pct[f"dma{n}"]
        change = ""
        if prev.get("total") and prev.get(f"dma{n}") is not None:
            diff = round(share - prev[f"dma{n}"] / prev["total"] * 100, 1)
            arrow, clr = ("▲", "#16a34a") if diff > 0 else ("▼", "#dc2626") if diff < 0 else ("●", subtext)
            change = f'<span style="color:{clr};font-size:12px;font-weight:700"> {arrow}{abs(diff):.1f}</span>'
        cards.append(
            f'<div class="stock-card" style="margin:0"><b>{n} DMA</b>'
            f'<div style="font-size:22px;font-weight:800">{share:.0f}%{change}</div>'
            f'<div style="font-size:12px">🟢 Above <b>{above}</b><br>🔴 Below <b>{total - above}</b></div>'
            f'<div style="background:#fecaca;border-radius:6px;height:8px;margin-top:6px">'
            f'<div style="width:{share:.1f}%;background:#4ade80;border-radius:6px;height:8px"></div></div></div>')
    st.markdown('<div style="display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px;margin-bottom:22px">'
                + "".join(cards) + "</div>", unsafe_allow_html=True)
    if prev:
        st.caption("▲▼ = change in percentage points from the previous day.")
    st.markdown(f"Advance **{b['advance']}** • Decline **{b['decline']}** • "
                f"52W High **{b['new_high']}** • 52W Low **{b['new_low']}**")

    hist = pd.DataFrame(payload.get("history", [])).tail(22)  # 1 mahina (trading days)
    if len(hist) > 1:
        st.markdown('<div style="font-size:18px;font-weight:800;margin:8px 0">📈 Breadth History</div>', unsafe_allow_html=True)
        days = pd.to_datetime(hist["date"]).dt.strftime("%d %b")
        clr = "#f8fafc" if DARK else "#0f172a"
        fig = go.Figure([go.Scatter(x=days, y=(hist[f"dma{n}"] / hist["total"] * 100).round(1),
                                    name=f"{n} DMA", mode="lines+markers") for n in (20, 50, 200)])
        fig.update_layout(height=320, font=dict(color=clr), paper_bgcolor="rgba(0,0,0,0)",
                          plot_bgcolor="rgba(0,0,0,0)", hovermode=False,
                          hoverlabel=dict(bgcolor="#1e293b" if DARK else "#ffffff", font_color=clr),
                          legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0, font=dict(color=clr)),
                          margin=dict(l=45, r=25, t=40, b=40))
        fig.update_xaxes(type="category", tickfont=dict(color=clr), fixedrange=True, nticks=6)
        fig.update_yaxes(tickfont=dict(color=clr), ticksuffix="%", fixedrange=True, automargin=True,
                         gridcolor="rgba(148,163,184,0.25)")
        st.plotly_chart(fig, use_container_width=True, theme=None, config={"staticPlot": True})
        st.caption("Percentage of stocks above their 20 / 50 / 200 DMA. A higher line means more stocks are strong.")

    st.markdown('<div style="font-size:18px;font-weight:800;margin:8px 0">🤝 Bulk / Block Deals</div>', unsafe_allow_html=True)
    if st.button("📄 View Bulk / Block Deals →", use_container_width=True):
        st.session_state.show_deals = True
        st.rerun()


def render_sector_turnover():
    payload = load_latest_scan() or {}
    df = pd.DataFrame(payload.get("stocks", []))
    if df.empty or "Sector" not in df:
        return
    df = df[df["Sector"].fillna("") != ""].copy()
    if df.empty:
        return
    st.subheader("💹 Turnover A/D Heatmap")
    choice = st.radio("Period", ["1 Day", "1 Week", "1 Month"], horizontal=True,
                      key="heat_period", label_visibility="collapsed")
    if choice == "1 Day":
        col = "Day Turnover (Cr)" if "Day Turnover (Cr)" in df else "Turnover (Cr)"
        period = "latest day" if col == "Day Turnover (Cr)" else "20-day average"
        df["up"] = df[col].where(df["1D (%)"] > 0, 0)
        df["down"] = df[col].where(df["1D (%)"] < 0, 0)
    else:
        tag, period = ("1W", "last 5 trading days") if choice == "1 Week" else ("1M", "last 21 trading days")
        col = f"TO {tag} (Cr)"
        if col not in df:
            st.info("Run the scan again with the new auto_scan.py to see this period.")
            return
        df["up"], df["down"] = df[f"Up {tag} (Cr)"], df[f"Down {tag} (Cr)"]
    g = df.groupby("Sector")[[col, "up", "down"]].sum()
    g = g[g[col] > 0].sort_values(col, ascending=False)
    g["ad"] = ((g["up"] - g["down"]) / g[col] * 100).round(0)

    tiles = []
    for name, r in g.iterrows():
        # A/D -100 = laal, 0 = grey, +100 = hara
        end = (21, 128, 61) if r["ad"] >= 0 else (185, 28, 28)
        w = min(abs(r["ad"]) / 100, 1)
        rgb = ",".join(str(round(m + (e - m) * w)) for m, e in zip((100, 116, 139), end))
        tiles.append(f'<div style="background:rgb({rgb});color:#fff;border-radius:6px;padding:8px">'
                     f'<div style="font-size:12px;line-height:1.3">{name}</div>'
                     f'<b style="font-size:17px">{r["ad"]:+.0f}%</b>'
                     f'<div style="font-size:11px">₹{r[col]:,.0f} Cr</div></div>')
    st.markdown('<div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(105px,1fr));gap:5px">'
                + "".join(tiles) + "</div>", unsafe_allow_html=True)
    st.caption(f"Sorted by turnover ({period}), biggest first. Green = more money in rising stocks, red = more in falling stocks.")

    st.subheader("🏭 Sector Turnover (₹ Cr)")
    table = pd.DataFrame({"Sector": g.index, "Turnover": g[col].round(0).values, "A/D %": g["ad"].values})
    st.dataframe(table, use_container_width=True, hide_index=True)


def render_sectors():
    st.subheader("🧭 Indices & Sector Strength")
    if st.button("🔄 Refresh Indices & Sectors", type="primary"):
        fetch_index_table.clear()
        load_nse_index_history.clear()

    # 1. Broad Market Indices (ABOVE Sectors)
    st.markdown("### 🏛️ Market Indices (select a row to see its chart)")
    with st.spinner("Loading market indices..."):
        idx_df = fetch_index_table(BROAD_INDICES)
    if not idx_df.empty:
        idx_event = st.dataframe(
            idx_df,
            use_container_width=True,
            hide_index=True,
            on_select="rerun",
            selection_mode="single-row",
            key="indices_table",
            column_config={"Sector": st.column_config.TextColumn("Index", pinned=True)},
        )
        if idx_event.selection.rows:
            chosen = idx_df.iloc[idx_event.selection.rows[0]]["Sector"]
            open_stock(BROAD_INDICES[chosen])
            st.rerun()
    else:
        st.warning("Market indices data not available.")

    with st.expander("📚 All other NSE indices"):
        rest = other_indices()
        if st.checkbox("Show", key="show_other_idx") and rest:
            rest_df = fetch_index_table(rest)
            event = st.dataframe(rest_df, use_container_width=True, hide_index=True,
                                 on_select="rerun", selection_mode="single-row", key="other_table")
            if event.selection.rows:
                open_stock(rest[rest_df.iloc[event.selection.rows[0]]["Sector"]])
                st.rerun()

    # 2. All Sectoral Indices
    st.markdown("### 📊 All Sector Indices (select a row to see its chart)")
    with st.spinner("Analyzing sector indices..."):
        sec = fetch_index_table(SECTOR_INDICES)
    if sec.empty:
        fetch_index_table.clear()
        st.warning("Sector data not available. Please refresh.")
        return

    span = st.radio("Period", ["Daily", "Weekly", "Monthly", "3 Month", "6 Month"], index=2, horizontal=True,
                    key="sector_period", label_visibility="collapsed")
    ret_col, ret_tag = {"Daily": ("1D (%)", "1D"), "Weekly": ("1W (%)", "1W"), "Monthly": ("1M (%)", "1M"),
                        "3 Month": ("3M (%)", "3M"), "6 Month": ("6M (%)", "6M")}[span]
    if sec[ret_col].isna().all():
        st.info(f"{span} data is not available.")
        return
    top_sec_name = sec.loc[sec[ret_col].idxmax(), "Sector"].replace("Nifty ", "")
    best = f"{sec[ret_col].max():+.2f}%"
    st.markdown(f"""
    <div style="display:grid;grid-template-columns:1.3fr 1fr;gap:8px;margin:6px 0 8px 0;">
      <div class="metric-card m-blue"><div class="m-label">Top Sector</div><div style="font-size:15px;font-weight:800;color:{m_val_clr};line-height:1.2;">{top_sec_name}</div></div>
      <div class="metric-card m-green"><div class="m-label">Best {ret_tag}</div><div style="font-size:16px;font-weight:800;color:{m_val_clr};line-height:1.2;">{best}</div></div>
    </div>
    """, unsafe_allow_html=True)

    bars = sec.dropna(subset=[ret_col]).sort_values(ret_col)  # sabse achha sector sabse upar
    clr = "#f8fafc" if DARK else "#0f172a"
    fig = go.Figure(go.Bar(
        x=bars[ret_col], y=bars["Sector"].str.replace("Nifty ", "", regex=False), orientation="h",
        text=[f"{v:+.1f}%" for v in bars[ret_col]], textposition="outside", cliponaxis=False,
        textfont=dict(color=clr, size=12),
        marker=dict(color=["#22c55e" if v >= 0 else "#ef4444" for v in bars[ret_col]])))
    low, high = min(bars[ret_col].min(), 0), max(bars[ret_col].max(), 0)
    pad = (high - low) * 0.4 or 1
    fig.update_layout(title=dict(text=f"Sector {span} Performance (%)", font=dict(color=clr)),
                      height=26 * len(bars) + 70, font=dict(color=clr),
                      paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                      margin=dict(l=10, r=10, t=50, b=10))
    fig.update_xaxes(range=[low - pad, high + pad], showticklabels=False, showgrid=False,
                     zeroline=True, zerolinecolor="#94a3b8")
    fig.update_yaxes(tickfont=dict(color=clr, size=12), automargin=True, dtick=1)
    st.plotly_chart(fig, use_container_width=True, theme=None, config={"staticPlot": True})

    order = st.radio("Sort by total score", ["High → Low", "Low → High"], horizontal=True, key="score_order")
    sec = sec.sort_values(["Total Score", "1M Score"], ascending=order == "Low → High",
                          na_position="last").reset_index(drop=True)
    st.caption("Total Score = 1M + 3M + 6M score (best possible 90).")

    sec_event = st.dataframe(
        sec,
        use_container_width=True,
        hide_index=True,
        on_select="rerun",
        selection_mode="single-row",
        key="sectors_table",
        column_config={"Sector": st.column_config.TextColumn("Sector", pinned=True)},
    )
    if sec_event.selection.rows:
        chosen = sec.iloc[sec_event.selection.rows[0]]["Sector"]
        open_stock(SECTOR_INDICES[chosen])
        st.rerun()


def render_filters():
    with st.container(key="filter_panel"):
        st.markdown('<div style="font-size:18px;font-weight:800;line-height:1.6;margin-bottom:8px">🎛️ Custom Filters</div>', unsafe_allow_html=True)
        save_col, reset_col = st.columns(2)
        save_col.button("💾 Save filters", on_click=save_filters, type="primary", use_container_width=True)
        reset_col.button("🔄 Reset filters", on_click=reset_filters, use_container_width=True)
        result_slot = st.empty()  # match count filter lagne ke baad bharega
        msg = st.session_state.pop("flash", None)  # agle click par apne aap hat jata hai
        if msg:
            st.success(msg)

        lo, hi = st.session_state.min_mcap, st.session_state.max_mcap
        mc_on = lo > 0 or hi > 0
        if lo > 0 and hi > 0:
            mc_text = f": {lo:.0f}–{hi:.0f} Cr"
        elif mc_on:
            mc_text = f": {lo:.0f}+ Cr" if lo > 0 else f": {hi:.0f} Cr tak"
        else:
            mc_text = " (₹ Cr)"
        with st.container(key="grp_mc"):
            with st.expander(f"💰 Market Cap{mc_text}", expanded=mc_on):
                mc1, mc2 = st.columns(2)
                mc1.number_input("Minimum", min_value=0.0, step=500.0, format="%.0f", key="min_mcap")
                mc2.number_input("Maximum", min_value=0.0, step=500.0, format="%.0f", key="max_mcap")
                st.caption("0 means no limit. Reset does not change these values.")

        with st.container(key="grp_setups"):
            render_setups()

        def set_preset(updates):
            st.session_state.update({k: v for k, v in DEFAULTS.items() if k not in KEEP_ON_RESET})
            st.session_state.update(updates)

        p1, p2, p3 = st.columns(3)
        p1.button("🔥 Fresh 52W + Deliv", use_container_width=True, on_click=set_preset, args=({
            "setup_tab": "Just Broke Out", "only_delivery": True, "min_rs_rating": 70, "min_daily_vol": 1.5
        },))
        p2.button("🎯 Stage 2 + Tight", use_container_width=True, on_click=set_preset, args=({
            "only_stage2": True, "only_tight3": True, "min_rs_rating": 65, "near_52w_pct": 15.0
        },))
        p3.button("⚡ VCP + RS High", use_container_width=True, on_click=set_preset, args=({
            "only_vcp": True, "only_rs_line": True, "only_above_21ema": True, "min_rs_rating": 70
        },))

        st.caption("Setup Focus")
        focus = [("All", "All Passed"), ("Broke Out", "Just Broke Out"), ("Basing", "Basing (Near High)")]
        for col, (text, value) in zip(st.columns(3), focus):
            col.button(text, key=f"focus_{text}", use_container_width=True,
                       type="primary" if st.session_state.setup_tab == value else "secondary",
                       on_click=st.session_state.update, kwargs={"setup_tab": value})
        st.checkbox("🆕 New Today", key="only_new")
        labels = {**{k: v[0] for k, v in FLAGS.items() if k != "only_new"}, **MA_FLAGS}
        groups = {
            "🚀 Breakout": ["only_ipo", "only_ipo_bo", "only_multiyear", "only_darvas", "only_fractal", "only_dpivot"],
            "📈 Trend & EMA": ["only_stage2", "only_ema_cross", "only_above_10ema", "only_above_21ema",
                              "only_above_all_ma", "only_ema_stack"],
            "🎯 Tight Pattern": ["only_vcp", "only_tight3", "only_inside_bar", "only_nr7"],
            "💪 Volume & Strength": ["only_pocket_pivot", "only_delivery", "only_rs_line", "only_d_rsi_ma"],
        }
        for g, (title, keys) in enumerate(groups.items()):
            n = sum(bool(st.session_state[k]) for k in keys)
            # band heading me bhi pata chale ki kitne filter lage hain
            with st.container(key=f"grp_{g}"):
                with st.expander(f"{title} ({n} ✓)" if n else title, expanded=n > 0):
                    for i in range(0, len(keys), 2):
                        for col, key in zip(st.columns(2), keys[i:i + 2]):
                            col.checkbox(labels[key], key=key,
                                         help="Price>10>21>50>200" if key == "only_ema_stack" else None)
        slider_groups = [
            ("🏷️ Price & Returns", [
                ("Near 52-week high (Within %)", 1.0, 100.0, 0.5, "%.1f%%", "near_52w_pct"),
                ("Min 1D Change (%)", -10.0, 15.0, 0.5, "%.1f%%", "min_1d_chg"),
                ("Min Gap Up (%)", -10.0, 10.0, 0.5, "%.1f%%", "min_gap_pct"),
                ("Min 1M Return (%)", -20.0, 50.0, 1.0, "%.0f%%", "min_1m_ret"),
                ("% From 50MA Range", -15.0, 50.0, 1.0, "%.0f%%", "from_50ma_range"),
            ]),
            ("📊 Volume & Liquidity", [
                ("Volume (Daily vs 20D Avg)", 0.0, 5.0, 0.1, "%.1fx", "min_daily_vol"),
                ("Min Avg Turnover (₹ Cr)", 0.0, 100.0, 1.0, "₹%.0f Cr", "min_turnover"),
            ]),
            ("⚡ Strength & RSI", [
                ("Min RS Rating", 1, 100, 1, "%d", "min_rs_rating"),
                ("Daily RSI Range", 0.0, 100.0, 1.0, "%.0f", "d_rsi_range"),
                ("Weekly RSI Range", 0.0, 100.0, 1.0, "%.0f", "w_rsi_range"),
            ]),
        ]
        with st.container(key="filter_sliders"):
            for g, (title, sliders) in enumerate(slider_groups, start=len(groups)):
                n = 0
                for *_, key in sliders:
                    value, default = st.session_state[key], DEFAULTS[key]
                    n += (tuple(value) != tuple(default)) if isinstance(default, tuple) else (value != default)
                with st.container(key=f"grp_{g}"):
                    with st.expander(f"{title} ({n} ✓)" if n else title, expanded=n > 0):
                        for label, lo, hi, step, fmt, key in sliders:
                            st.slider(label, lo, hi, step=step, format=fmt, key=key)

    return result_slot


def apply_filters(df):
    s = st.session_state
    lo, hi = s.from_50ma_range
    if s.near_52w_pct < 100.0:
        df = df[df["pct_below_52w"] <= s.near_52w_pct]
    if s.min_daily_vol > 0.0:
        df = df[df["Daily Vol"] >= s.min_daily_vol]
    if s.min_rs_rating > 1:
        df = df[df["RS (100)"] >= s.min_rs_rating]
    if s.min_1d_chg > -10.0:
        df = df[df["1D (%)"] >= s.min_1d_chg]
    if s.min_1m_ret > -20.0:
        df = df[df["1M (%)"] >= s.min_1m_ret]
    if (lo, hi) != (-15.0, 50.0):
        df = df[df["From 50MA (%)"].between(lo, hi)]
    if s.setup_tab == "Just Broke Out":
        df = df[df["is_fresh_bo"]]
    elif s.setup_tab == "Basing (Near High)":
        df = df[(~df["is_fresh_bo"]) & (df["pct_below_52w"] <= 15.0)]
    for key, (label, col) in FLAGS.items():
        if s[key]:
            if col in df:
                df = df[df[col].fillna(False).astype(bool)]
            else:
                st.warning(f"'{label}' data is not in the scan file. Please run the scan again.")
    if (s.only_ema_stack or s.only_above_all_ma) and "EMA10" not in df:
        st.warning("10 EMA data is not in the scan file. Please run the scan again.")
        df = df.assign(EMA10=np.nan)
    if s.only_ema_stack:
        df = df[(df["MA200"] > 0) & (df["MA50"] > 0) & (df["Price (₹)"] > df["EMA10"]) & (df["EMA10"] > df["EMA21"]) & (df["EMA21"] > df["MA50"]) & (df["MA50"] > df["MA200"])]
    if s.only_above_all_ma:
        df = df[(df["MA200"] > 0) & (df["MA50"] > 0) & (df["Price (₹)"] > df[["EMA10", "EMA21", "MA50", "MA200"]].max(axis=1))]
    if "Turnover (Cr)" in df:
        df = df[df["Turnover (Cr)"] >= s.min_turnover]
    if s.min_mcap > 0 or s.max_mcap > 0:
        if "Mcap (Cr)" in df:
            mcap = pd.to_numeric(df["Mcap (Cr)"], errors="coerce")
            keep = mcap >= s.min_mcap
            if s.max_mcap > 0:
                keep &= mcap <= s.max_mcap
            df = df[keep]
        else:
            st.warning("Market cap data is not in the scan file. Please run the scan again.")
    if "Gap (%)" in df and s.min_gap_pct > -10:
        df = df[df["Gap (%)"] >= s.min_gap_pct]
    for col, rng in (("d_rsi", s.d_rsi_range), ("w_rsi", s.w_rsi_range)):
        if col in df and tuple(rng) != (0.0, 100.0):
            df = df[df[col].between(*rng)]
    return df.sort_values(["RS (100)", "Daily Vol"], ascending=False).reset_index(drop=True)


def render_scanner(payload):
    if not payload or not payload.get("stocks"):
        st.info("⏳ `latest_scan.json` not found. Run the scan workflow in GitHub Actions.")
        return
    result_slot = render_filters() if st.session_state.show_filters else None

    updated = payload.get("updated_at", "Latest")
    st.caption(f"🟢 Last Auto-Scan: **{updated}**")
    try:
        when = datetime.strptime(updated, "%d %b %Y, %I:%M %p IST")
        now = datetime.now(timezone(timedelta(hours=5, minutes=30))).replace(tzinfo=None)
        if now - when > timedelta(days=4):
            st.warning("⚠️ Scan data is more than 4 days old.")
    except ValueError:
        pass

    all_df = pd.DataFrame(payload["stocks"])
    df = apply_filters(all_df)
    names = dict(zip(nse_master["SYMBOL"], nse_master["NAME OF COMPANY"]))
    df.insert(df.columns.get_loc("Symbol") + 1, "Company", df["Symbol"].map(names).fillna(""))

    if "Sector" in df:
        sector = df.pop("Sector").fillna("")
        df.insert(df.columns.get_loc("Company") + 1, "Sector", sector)
    total_scanned = payload.get("total_scanned", len(all_df))
    matches = len(df)
    breakouts = int(df["is_fresh_bo"].sum())
    pocket_pivots = int(df["is_pocket_pivot"].sum())

    st.markdown(f"""
    <div class="metrics-row">
      <div class="metric-card m-blue"><div class="m-label">Scanned</div><div class="m-val">{total_scanned}</div></div>
      <div class="metric-card m-green"><div class="m-label">Matches</div><div class="m-val">{matches}</div></div>
      <div class="metric-card m-red"><div class="m-label">Breakouts</div><div class="m-val">{breakouts}</div></div>
      <div class="metric-card m-yellow"><div class="m-label">Pocket<br>Pivots</div><div class="m-val">{pocket_pivots}</div></div>
    </div>
    """, unsafe_allow_html=True)

    if result_slot is not None:
        shown = df
        pick = st.session_state.get("sector_pick")
        if pick and "Sector" in df and (df["Sector"] == pick).any():
            shown = df[df["Sector"] == pick]
        result_slot.button(f"✅ {len(shown)} stocks match · Show results", key="show_results", type="primary",
                           use_container_width=True, on_click=st.session_state.update,
                           kwargs={"show_filters": False})

    if df.empty:
        st.warning("No stocks matched. Try relaxing the filters.")
        return

    counts = df["Sector"][df["Sector"] != ""].value_counts().sort_index() if "Sector" in df else {}
    if len(counts):
        if st.session_state.get("sector_pick") not in counts.index:
            st.session_state.sector_pick = None
        picked = st.selectbox("Sector", list(counts.index), index=None, key="sector_pick",
                              format_func=lambda n: f"{n} ({counts[n]})",
                              placeholder="🏭 All sectors", label_visibility="collapsed")
        if picked:
            df = df[df["Sector"] == picked]
    else:
        st.caption("🏭 Sector list will appear after the next scan.")

    v1, v2 = st.columns(2)
    if v1.button("📊 Table", use_container_width=True,
                 type="primary" if st.session_state.view_mode == "Table" else "secondary"):
        st.session_state.view_mode = "Table"
        st.rerun()
    if v2.button("📱 Cards", use_container_width=True,
                 type="primary" if st.session_state.view_mode == "Cards" else "secondary"):
        st.session_state.view_mode = "Cards"
        st.rerun()

    if st.session_state.view_mode == "Cards":
        badges = [("is_ipo_bo", "bo", "🚀 IPO Breakout"), ("is_ipo", "pp", "🆕 IPO"),
                  ("is_fresh_bo", "bo", "🔥 52W Breakout"), ("is_pocket_pivot", "pp", "⚡ Pocket Pivot"),
                  ("is_multiyear_bo", "bo", "🏔️ Multiyear BO"), ("is_stage2", "s2", "Stage 2"), ("above_10", "ema", "Above 10 EMA"), ("above_21", "ema", "Above 21 EMA"),
                  ("is_new", "bo", "🆕 New Today"), ("is_vcp", "s2", "VCP"),
                  ("is_tight3", "s2", "3D Tight"), ("is_inside_bar", "pp", "Inside Bar"),
                  ("is_nr7", "ema", "NR7"), ("is_rs_line_high", "pp", "RS Line High"),
                  ("is_high_delivery", "ema", "High Delivery")]
        for _, r in df.head(st.session_state.card_limit).iterrows():
            tags = "".join(f'<span class="badge badge-{css}">{text}</span>' for col, css, text in badges if r.get(col))
            if r["Daily Vol"] >= 10:
                tags += '<span class="badge badge-bo">⚠️ Volume outlier</span>'
            clr = "#15803d" if r["1D (%)"] >= 0 else "#dc2626"
            st.markdown(f"""
            <div class="stock-card">
              <b style="font-size:18px">{r['Symbol']}</b>
              <span class="rs-box" style="float:right">RS {int(r['RS (100)'])} ({int(r['RS Δ']):+d})</span>
              <div style="font-size:12px;color:{subtext}">{r['Company']}{' • ' + r['Sector'] if r.get('Sector') else ''}</div>
              <div>{tags}</div>
              <div style="margin-top:6px;font-size:13px">₹{r['Price (₹)']} (<span style="color:{clr}">{r['1D (%)']:+}%</span>)
              • Vol <b>{r['Daily Vol']}x</b> • 52W <b>-{r['pct_below_52w']}%</b></div>
            </div>""", unsafe_allow_html=True)
            st.button(f"📊 Open {r['Symbol']} Chart", key=f"btn_{r['Symbol']}", use_container_width=True,
                      on_click=open_stock, args=(r["Symbol"],))
        if len(df) > st.session_state.card_limit:
            if st.button("⬇️ Load more", use_container_width=True):
                st.session_state.card_limit += 40
                st.rerun()
    else:
        cols = [
            "Symbol",
            "Company",
            "Sector",
            "Price (₹)",
            "1D (%)",
            "RS (100)",
            "RS Δ",
            "Daily Vol",
            "Weekly Vol",
            "Deliv %",
            "Weekly Deliv %",
            "Turnover (Cr)",
            "Mcap (Cr)",
            "1M (%)",
            "From 50MA (%)",
            "ATR (%)",
            "EMA (10/21/50/200)",
        ]
        # purani scan file me column ka naam alag hai: naya scan aane tak wahi dikhao
        for old in ("MA (10/21/50/200)", "MA (21/50/200)"):
            if "EMA (10/21/50/200)" not in df and old in df:
                cols[cols.index("EMA (10/21/50/200)")] = old
                break
        # Agar scan JSON me alag naam se hon ya abhi missing hon toh app crash na ho
        if "Weekly Vol" not in df.columns:
            df["Weekly Vol"] = df["Weekly Volume"] if "Weekly Volume" in df.columns else "—"
        if "Weekly Deliv %" not in df.columns:
            df["Weekly Deliv %"] = df["Weekly Delivery %"] if "Weekly Delivery %" in df.columns else "—"
        st.markdown('<div style="height:10px;"></div>', unsafe_allow_html=True)
        show = df[[c for c in cols if c in df]].copy()
        if "is_new" in df:  # aaj naye aaye stock ke aage 🆕
            show["Symbol"] = show["Symbol"].mask(df["is_new"].fillna(False).astype(bool), "🆕 " + show["Symbol"])
        event = st.dataframe(
            show,
            use_container_width=True,
            hide_index=True,
            on_select="rerun",
            selection_mode="single-row",
            key="pro_table",
            column_config={
                "Symbol": st.column_config.TextColumn("Symbol", pinned=True),
                "Sector": st.column_config.TextColumn("Sector", width="medium"),
            },
        )
        if event.selection.rows:
            open_stock(df.iloc[event.selection.rows[0]]["Symbol"])
            st.rerun()

    st.download_button("⬇️ Download CSV", df.to_csv(index=False).encode("utf-8"),
                       "technofunda_pro_scan.csv", "text/csv", use_container_width=True)


nse_master = get_nse_master()
s1, s2 = st.columns([4.5, 1])
s1.selectbox("Search Stock", nse_master["LABEL"].tolist(), index=None, key="search_box",
             on_change=open_from_search, label_visibility="collapsed",
             placeholder="🔎 Type a ticker or company name...")
s2.button("Open Chart", type="primary", use_container_width=True, on_click=open_from_search)

t1, t2, t3 = st.columns([1.2, 1.2, 1.3])
if t1.button("📈 Stocks", use_container_width=True,
             type="primary" if st.session_state.mode == "Stocks" else "secondary"):
    st.session_state.mode = "Stocks"
    st.session_state.selected_stock = None
    st.session_state.show_deals = False
    st.rerun()
if t2.button("🧭 Sectors", use_container_width=True,
             type="primary" if st.session_state.mode == "Sectors" else "secondary"):
    st.session_state.mode = "Sectors"
    st.session_state.selected_stock = None
    st.session_state.show_deals = False
    st.rerun()
b1, b2 = st.columns(2)
if b1.button("📊 Market Breadth", use_container_width=True,
             type="primary" if st.session_state.mode == "Breadth" else "secondary"):
    st.session_state.mode = "Breadth"
    st.session_state.selected_stock = None
    st.session_state.show_deals = False
    st.rerun()
if b2.button("🏦 Institutional Data", use_container_width=True,
             type="primary" if st.session_state.mode == "Institutional" else "secondary"):
    st.session_state.mode = "Institutional"
    st.session_state.selected_stock = None
    st.session_state.show_deals = False
    st.rerun()
on_list = (st.session_state.mode == "Stocks" and not st.session_state.selected_stock
           and not st.session_state.show_deals)
if t3.button("✖️ Hide" if on_list and st.session_state.show_filters else "⚙️ Filters", use_container_width=True):
    # Filters stock list par lagte hain, isliye dusre page se pehle wahan jao
    st.session_state.show_filters = not st.session_state.show_filters if on_list else True
    st.session_state.mode = "Stocks"
    st.session_state.selected_stock = None
    st.session_state.show_deals = False
    st.rerun()

if st.session_state.selected_stock:
    render_stock_detail(st.session_state.selected_stock)
elif st.session_state.show_deals:
    render_deals()
elif st.session_state.mode == "Breadth":
    render_breadth()
    render_sector_turnover()
elif st.session_state.mode == "Sectors":
    render_sectors()
elif st.session_state.mode == "Institutional":
    render_institutional()
else:
    render_scanner(load_latest_scan())
