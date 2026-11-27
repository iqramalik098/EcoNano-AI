import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
from datetime import datetime

st.set_page_config(
    page_title="EcoNano AI | Water Innovation Lab",
    page_icon="💧",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ----------------------- HIGH CONTRAST THEME ------------------------
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700;800&family=Manrope:wght@600;700;800&display=swap');

:root {
    --navy: #12345A;
    --dark: #172B4D;
    --text: #26364A;
    --muted: #475569;
    --blue: #075985;
    --teal: #087F75;
    --white: #FFFFFF;
    --border: #B8C7D8;
}

/* MAIN BACKGROUND */
.stApp {
    background: #F1F5F9 !important;
    color: var(--dark) !important;
    font-family: 'DM Sans', sans-serif;
    color-scheme: light;
}

.block-container {
    max-width: 1450px;
    padding-top: 1.5rem;
    padding-bottom: 3rem;
}

/* HEADINGS */
h1, h2, h3, h4, h5 {
    color: var(--navy) !important;
    font-family: 'Manrope', sans-serif !important;
    font-weight: 800 !important;
}

/* GENERAL TEXT */
p, li, label, .stMarkdown, .stCaption {
    color: var(--text) !important;
}

/* SIDEBAR */
[data-testid="stSidebar"] {
    background: #E2EAF3 !important;
    border-right: 2px solid #B8C7D8;
}

[data-testid="stSidebar"] * {
    color: #172B4D !important;
}

[data-testid="stSidebar"] [data-testid="stRadio"] label {
    font-weight: 700 !important;
}

/* HERO SECTION */
.hero {
    padding: 2.2rem;
    border-radius: 22px;
    background: #DCEBFA !important;
    border: 2px solid #A8C5E2;
    box-shadow: 0 8px 22px rgba(18,52,90,0.08);
}

.hero h1 {
    color: #12345A !important;
    font-size: clamp(2.4rem, 5vw, 4rem);
}

.hero p {
    color: #26364A !important;
    font-size: 1.05rem;
}

.hero-kicker {
    color: #075985 !important;
    font-weight: 800;
    letter-spacing: 2px;
}

/* SECTION LABELS */
.section-kicker {
    color: #087F75 !important;
    font-weight: 800;
    letter-spacing: 2px;
}

/* FEATURE CARDS */
.feature-card {
    min-height: 155px;
    padding: 1.25rem;
    border-radius: 17px;
    background: #123F5A !important;
    border: 2px solid #0B526F;
    box-shadow: 0 7px 18px rgba(18,52,90,0.12);
}

.feature-card h3,
.feature-card p,
.feature-card span,
.feature-card div {
    color: #FFFFFF !important;
}

/* INFORMATION CARDS */
.info-card {
    background: #FFFFFF !important;
    border: 2px solid #B8C7D8;
    border-radius: 15px;
    padding: 1.2rem;
    color: #172B4D !important;
}

.info-card * {
    color: #172B4D !important;
}

/* WARNING BOX */
.callout {
    background: #FFF4D6 !important;
    border: 2px solid #D6A52B;
    border-left: 6px solid #A66B00;
    border-radius: 12px;
    padding: 1rem;
    color: #573B00 !important;
}

.callout * {
    color: #573B00 !important;
}

/* SUCCESS BOX */
.success-panel {
    background: #DDF4E7 !important;
    border: 2px solid #5AAB79;
    border-radius: 15px;
    padding: 1.2rem;
    color: #164B2B !important;
}

.success-panel * {
    color: #164B2B !important;
}

/* METRIC CARDS */
[data-testid="stMetric"] {
    background: #FFFFFF !important;
    border: 2px solid #B8C7D8;
    border-radius: 15px;
    padding: 15px;
}

[data-testid="stMetricLabel"] {
    color: #334155 !important;
    font-weight: 700 !important;
}

[data-testid="stMetricValue"] {
    color: #075985 !important;
    font-weight: 800 !important;
}

/* TEXT INPUTS */
.stTextInput input,
.stNumberInput input,
.stTextArea textarea {
    background: #FFFFFF !important;
    color: #172B4D !important;
    border: 2px solid #94A3B8 !important;
    border-radius: 8px !important;
}

/* SELECTBOX AND DROPDOWNS */
[data-baseweb="select"] > div {
    background: #FFFFFF !important;
    color: #172B4D !important;
    border: 1px solid #64748B !important;
}

[data-baseweb="select"] * {
    color: #172B4D !important;
}

[data-baseweb="popover"],
[data-baseweb="menu"],
[role="listbox"] {
    background: #FFFFFF !important;
}

[role="option"] {
    background: #FFFFFF !important;
    color: #172B4D !important;
}

[role="option"]:hover {
    background: #DBEAFE !important;
    color: #12345A !important;
}

/* SLIDERS */
[data-testid="stSlider"] {
    color: #075985 !important;
}

/* BUTTONS */
.stButton > button,
.stDownloadButton > button,
.stFormSubmitButton > button {
    background: #075985 !important;
    color: #FFFFFF !important;
    border: 2px solid #075985 !important;
    border-radius: 10px !important;
    font-weight: 800 !important;
    min-height: 2.8rem;
}

.stButton > button *,
.stDownloadButton > button *,
.stFormSubmitButton > button * {
    color: #FFFFFF !important;
}

.stButton > button:hover,
.stDownloadButton > button:hover,
.stFormSubmitButton > button:hover {
    background: #123F5A !important;
    border-color: #123F5A !important;
}

/* TABS */
.stTabs [data-baseweb="tab"] {
    color: #334155 !important;
    font-weight: 800 !important;
}

.stTabs [aria-selected="true"] {
    color: #075985 !important;
    border-bottom: 3px solid #075985 !important;
}

/* DATA TABLES */
[data-testid="stDataFrame"] {
    background: #FFFFFF !important;
    border: 2px solid #B8C7D8;
    border-radius: 12px;
}

/* ALERTS */
[data-testid="stAlert"] {
    border-radius: 12px;
}

/* DIVIDERS */
hr {
    border-color: #B8C7D8 !important;
}

/* CAPTIONS */
[data-testid="stCaptionContainer"] {
    color: #475569 !important;
}

</style>
""", unsafe_allow_html=True)
    )
    st.subheader("What the prototype currently does")
    st.markdown(
        "- Accepts hypothetical pollutant and treatment-condition inputs\n"
        "- Compares four candidate material categories using an illustrative formula\n"
        "- Visualizes parameter sensitivity for pH and contact time\n"
        "- Provides material mechanisms and sustainability discussion prompts\n"
        "- Generates a downloadable HTML scenario report"
    )
    st.subheader("What it does not do")
    st.markdown(
        "- Does not analyze a real water sample or connect to a sensor\n"
        "- Does not contain a trained or validated machine-learning model\n"
        "- Does not predict certified pollutant removal efficiency\n"
        "- Does not determine drinking-water safety\n"
        "- Does not replace laboratory testing, peer-reviewed evidence or regulatory guidance"
    )
    st.subheader("How the illustrative score is constructed")
    st.write(
        "The heuristic combines a material-specific base value, pollutant-category compatibility, "
        "a hypothetical pH response, a contact-time response and a concentration penalty. "
        "Coefficients are demonstration assumptions, not fitted experimental parameters."
    )
    st.error("Never use this prototype as the sole basis for real water-treatment decisions.")
    st.caption(f"EcoNano AI • Educational prototype • Report timestamp: {datetime.now():%d %b %Y}")
