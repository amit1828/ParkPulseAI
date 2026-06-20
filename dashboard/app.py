"""
ParkPulseAI – Interactive Decision Dashboard
Bengaluru Traffic Enforcement Intelligence System
"""
import streamlit as st

st.set_page_config(
    page_title="ParkPulseAI – Bengaluru Traffic Intelligence",
    page_icon="🚦",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Global CSS ───────────────────────────────────────────────────────────────
st.markdown("""
<style>
    [data-testid="stSidebar"] { background: linear-gradient(180deg, #0a0e1a 0%, #0d1526 100%); }
    .metric-card {
        background: linear-gradient(135deg, #0f1f3d 0%, #1a2d52 100%);
        border: 1px solid #2a4a7f;
        border-radius: 12px;
        padding: 1.2rem;
        text-align: center;
        margin-bottom: 0.5rem;
    }
    .metric-card .value { font-size: 2.2rem; font-weight: 800; color: #4fc3f7; }
    .metric-card .label { font-size: 0.8rem; color: #90a4ae; text-transform: uppercase; letter-spacing: 0.08em; }
    .risk-critical { color: #ff1744; font-weight: 700; }
    .risk-high     { color: #ff6d00; font-weight: 700; }
    .risk-medium   { color: #ffea00; font-weight: 700; }
    .risk-low      { color: #69f0ae; font-weight: 700; }
    .section-header {
        border-left: 4px solid #4fc3f7;
        padding-left: 0.8rem;
        margin: 1.2rem 0 0.8rem 0;
        font-size: 1.1rem;
        font-weight: 700;
        color: #e0e0e0;
    }
</style>
""", unsafe_allow_html=True)

# ── Sidebar Navigation ───────────────────────────────────────────────────────
st.sidebar.markdown("""
<div style='text-align:center; padding: 1rem 0 0.5rem'>
  <span style='font-size:2rem'>🚦</span><br>
  <span style='font-size:1.3rem; font-weight:800; color:#4fc3f7'>ParkPulse<span style='color:#ff6d00'>AI</span></span><br>
  <span style='font-size:0.72rem; color:#78909c; letter-spacing:.1em'>BENGALURU TRAFFIC INTELLIGENCE</span>
</div>
<hr style='border-color:#1e3a5f; margin:0.5rem 0'>
""", unsafe_allow_html=True)

PAGE_MAP = {
    "🏙️  City Overview":          "pages.City_Overview",
    "🗺️  Hotspot Map":            "pages.Hotspot_Map",
    "⚠️  Risk Intelligence":       "pages.Risk_Intelligence",
    "📈  Forecasting":             "pages.Forecasting",
    "🚔  Resource Planner":        "pages.Resource_Planner",
    "🤖  AI Copilot":              "pages.AI_Copilot",
}

page_key = st.sidebar.radio("Navigation", list(PAGE_MAP.keys()), label_visibility="collapsed")

st.sidebar.markdown("""
<hr style='border-color:#1e3a5f; margin:0.8rem 0'>
<div style='font-size:0.7rem; color:#546e7a; text-align:center; padding-bottom:1rem'>
  <b style='color:#4fc3f7'>ParkPulseAI v1.0</b><br>
  Data: Bengaluru Traffic Police (ASTraM)<br>
  Maps: MapmyIndia SDK<br>
  ML: DBSCAN + GBM Forecaster<br>
  <span style='color:#78909c'>Powered by Flipkart × GRIDLOCK 2.0</span>
</div>
""", unsafe_allow_html=True)

# ── Dynamic Page Load ────────────────────────────────────────────────────────
import importlib, sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

module_path = PAGE_MAP[page_key]
mod = importlib.import_module(module_path)
mod.render()
