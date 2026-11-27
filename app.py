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

# -------------------------------------------------------------------
# EcoNano AI — educational computational prototype.
# All scores are illustrative heuristics, not measured or validated data.
# -------------------------------------------------------------------
MATERIALS = {
    "ZnO": {
        "fit": ["Dye", "Pharmaceutical"],
        "mechanism": "Photocatalysis: light-generated reactive species may degrade selected organic pollutants.",
        "base": 72, "ph": 7.0, "time": 55, "green": 3.5, "reuse": 3, "cost": 4,
        "caution": "Depends on light source, catalyst loading, water matrix and pollutant chemistry.",
        "tag": "Photocatalyst", "icon": "☀️",
    },
    "TiO₂": {
        "fit": ["Dye", "Pharmaceutical"],
        "mechanism": "Photocatalysis under suitable UV or modified visible-light conditions.",
        "base": 76, "ph": 7.0, "time": 60, "green": 4.0, "reuse": 4, "cost": 3,
        "caution": "Many formulations require UV; reactor and illumination strongly affect performance.",
        "tag": "Photocatalyst", "icon": "✨",
    },
    "Fe₃O₄": {
        "fit": ["Heavy metal ion", "Dye"],
        "mechanism": "Adsorption and magnetic separation; surface modification changes selectivity.",
        "base": 68, "ph": 6.5, "time": 45, "green": 3.5, "reuse": 4, "cost": 3,
        "caution": "Uptake depends on ion identity, surface chemistry, competing ions and pH.",
        "tag": "Magnetic adsorbent", "icon": "🧲",
    },
    "Biochar composite": {
        "fit": ["Heavy metal ion", "Dye", "Pharmaceutical"],
        "mechanism": "Adsorption through porous structure and surface functional groups.",
        "base": 70, "ph": 6.5, "time": 50, "green": 4.5, "reuse": 3, "cost": 4,
        "caution": "Properties vary with feedstock and production conditions; spent adsorbent needs safe handling.",
        "tag": "Bio-based composite", "icon": "🌿",
    },
}
POLLUTANTS = ["Dye", "Heavy metal ion", "Pharmaceutical"]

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

# ------------------------------ HELPERS -----------------------------
def score(material, pollutant, concentration, ph, minutes):
    """Transparent demonstration heuristic; not a physical model."""
    d = MATERIALS[material]
    compatibility = 1.0 if pollutant in d["fit"] else 0.82
    ph_factor = max(0.55, 1 - abs(ph - d["ph"]) * 0.055)
    time_factor = 1 - np.exp(-max(minutes, 1) / d["time"])
    concentration_factor = 1 / (1 + 0.12 * max(concentration, 0))
    value = d["base"] * compatibility * ph_factor * (0.35 + 0.75 * time_factor) * concentration_factor
    return float(np.clip(value, 5, 95))


def compare(pollutant, concentration, ph, minutes):
    rows = []
    for name, details in MATERIALS.items():
        rows.append({
            "Material": name,
            "Illustrative score (%)": round(score(name, pollutant, concentration, ph, minutes), 1),
            "Pollutant fit": "Good research fit" if pollutant in details["fit"] else "Needs validation",
            "Green profile (1–5)": details["green"],
            "Reusability (1–5)": details["reuse"],
            "Relative cost score (1–5)": details["cost"],
        })
    return pd.DataFrame(rows).sort_values(
        "Illustrative score (%)", ascending=False
    ).reset_index(drop=True)


def plot_layout(fig, height=390):
    fig.update_layout(
        height=height,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(255,255,255,0.95)",
        font=dict(family="DM Sans, sans-serif", color="#26364A"),
        title_font=dict(size=18, color="#12345A"),
        margin=dict(l=18, r=18, t=58, b=22),
        xaxis=dict(showgrid=False, zeroline=False, tickfont=dict(color="#26364A")),
        yaxis=dict(gridcolor="#DCE5EF", zeroline=False, tickfont=dict(color="#26364A")),
        legend_title_text="",
    )
    return fig


def report_html(inputs, ranked):
    rows = "".join(
        f"<tr><td>{r['Material']}</td><td>{r['Illustrative score (%)']}</td><td>{r['Pollutant fit']}</td></tr>"
        for _, r in ranked.iterrows()
    )
    return f"""<!doctype html><html><meta charset="utf-8"><title>EcoNano AI scenario report</title>
    <body style="font-family:Arial,sans-serif;margin:40px;color:#173b36;background:#f6fffb">
    <div style="background:#d9eafa;padding:28px;border-radius:18px">
    <h1>💧 EcoNano AI — Scenario Report</h1><p>Computational water-remediation exploration</p></div>
    <p>Generated: {datetime.now():%Y-%m-%d %H:%M}</p>
    <h2>Scenario inputs</h2><p>Pollutant: {inputs['pollutant']} | Concentration: {inputs['concentration']} mg/L |
    pH: {inputs['ph']} | Contact time: {inputs['minutes']} min</p>
    <h2>Candidate comparison</h2><table style="border-collapse:collapse" border="1" cellpadding="10">
    <tr style="background:#dceafa"><th>Material</th><th>Illustrative score</th><th>Fit</th></tr>{rows}</table>
    <p style="background:#fff4d6;padding:14px;border-radius:8px"><b>Important limitation:</b>
    Scores are demonstration heuristic outputs, not experimental data or validated AI predictions.
    They do not establish actual removal efficiency or drinking-water safety.</p></body></html>""".encode("utf-8")


def show_science_note(text="Scores are illustrative heuristic outputs, not measured removal efficiencies or validated predictions."):
    st.markdown(
        f'<div class="callout">🔎 <b>Scientific note:</b> {text}</div>',
        unsafe_allow_html=True,
    )


def material_cards():
    cols = st.columns(4)
    for col, (name, d) in zip(cols, MATERIALS.items()):
        with col:
            st.markdown(
                f'<div class="feature-card"><div style="font-size:1.7rem">{d["icon"]}</div>'
                f'<h3>{name}</h3><p>{d["tag"]}</p></div>',
                unsafe_allow_html=True,
            )


# ------------------------------- SIDEBAR ----------------------------
st.sidebar.markdown("## 💧 EcoNano AI")
st.sidebar.caption("NANOTECHNOLOGY • WATER INNOVATION")
page = st.sidebar.radio(
    "EXPLORE THE PLATFORM",
    [
        "Home", "Water Analyzer", "What-if Simulator", "Material Explorer",
        "AI Comparison", "Sustainability", "Research Library", "About & Limitations",
    ],
)
st.sidebar.divider()
st.sidebar.markdown("**Prototype status**")
st.sidebar.success("Computational demo")
st.sidebar.caption("No live sensor or laboratory data is connected.")
st.sidebar.markdown("---")
st.sidebar.caption("Built around green chemistry, nanomaterials and responsible innovation.")

# -------------------------------- HOME ------------------------------
if page == "Home":
    st.markdown("""
    <div class="hero">
      <div class="hero-kicker">Green chemistry • Nanotechnology • Water innovation</div>
      <h1>EcoNano AI</h1>
      <p>Explore candidate nanomaterials for water remediation, compare hypothetical treatment
      conditions and discover the science behind responsible water-treatment research.</p>
    </div>
    """, unsafe_allow_html=True)
    st.write("")
    cols = st.columns(4)
    home_cards = [
        ("🧪", "Water Analyzer", "Explore a pollutant scenario and compare candidate materials."),
        ("⚙️", "What-if Simulator", "See how the illustrative score changes with pH and contact time."),
        ("🔬", "Material Explorer", "Discover four candidate nanomaterials and their mechanisms."),
        ("🌱", "Sustainability", "Compare indicative green-profile and reuse considerations."),
    ]
    for col, (icon, title, desc) in zip(cols, home_cards):
        with col:
            st.markdown(
                f'<div class="feature-card"><div style="font-size:1.8rem">{icon}</div>'
                f'<h3>{title}</h3><p>{desc}</p></div>',
                unsafe_allow_html=True,
            )
    st.write("")
    st.markdown('<div class="section-kicker">THE CHALLENGE</div>', unsafe_allow_html=True)
    st.subheader("Cleaner water needs smarter material choices.")
    st.write(
        "Different contaminants behave differently. No single nanomaterial is universally best. "
        "EcoNano AI is an educational interface for exploring research candidates—not a treatment "
        "control system or a substitute for experimental validation."
    )
    st.markdown("### 🧬 Candidate material landscape")
    material_cards()
    st.write("")
    show_science_note(
        "Current scores are generated by a transparent demonstration formula. "
        "They are not trained-model predictions, experimental findings or certified treatment results."
    )

# --------------------------- WATER ANALYZER -------------------------
elif page == "Water Analyzer":
    st.markdown('<div class="section-kicker">SCENARIO WORKSPACE</div>', unsafe_allow_html=True)
    st.title("🧪 Water Analyzer")
    st.write("Set up a hypothetical contaminated-water scenario to explore candidate materials.")
    with st.form("water_analysis_form"):
        left, right = st.columns(2)
        with left:
            pollutant = st.selectbox("Pollutant category", POLLUTANTS, key="wa_pollutant")
            concentration = st.slider("Initial concentration (mg/L)", 1, 200, 50, key="wa_concentration")
        with right:
            ph = st.slider("Water pH", 2.0, 12.0, 7.0, 0.1, key="wa_ph")
            minutes = st.slider("Contact time (minutes)", 5, 240, 60, 5, key="wa_minutes")
        run = st.form_submit_button("✨ Analyze scenario", use_container_width=True)

    if run:
        ranked = compare(pollutant, concentration, ph, minutes)
        st.session_state["analysis_result"] = {
            "pollutant": pollutant,
            "concentration": concentration,
            "ph": ph,
            "minutes": minutes,
            "ranked": ranked,
        }

    if "analysis_result" in st.session_state:
        data = st.session_state["analysis_result"]
        ranked = data["ranked"]
        best = ranked.iloc[0]
        st.divider()
        st.markdown('<div class="section-kicker">YOUR SCENARIO RESULTS</div>', unsafe_allow_html=True)
        st.subheader("Candidate screening overview")
        m1, m2, m3 = st.columns(3)
        m1.metric("🏆 Top heuristic candidate", best["Material"])
        m2.metric("Illustrative score", f"{best['Illustrative score (%)']}%")
        m3.metric("Contact time", f"{data['minutes']} min")
        chart = px.bar(
            ranked,
            x="Material",
            y="Illustrative score (%)",
            color="Material",
            text="Illustrative score (%)",
            title="Candidate comparison • illustrative score",
            color_discrete_sequence=["#087F75", "#247BA0", "#7256A8", "#B7791F"],
        )
        chart.update_traces(textposition="outside", marker_line_width=0)
        chart.update_yaxes(range=[0, 108], title="Illustrative score (%)")
        st.plotly_chart(plot_layout(chart, 410), use_container_width=True)
        st.subheader("📊 Detailed comparison")
        st.dataframe(ranked, use_container_width=True, hide_index=True)
        st.markdown(
            f'<div class="success-panel"><b>Leading candidate in this scenario: {best["Material"]}</b><br>'
            f'{MATERIALS[best["Material"]]["mechanism"]}</div>',
            unsafe_allow_html=True,
        )
        st.write("")
        show_science_note(
            "A higher score only means the candidate ranks higher under this app's assumptions. "
            "It does not prove real-world removal efficiency or drinking-water safety."
        )
        st.download_button(
            "⬇️ Download scenario report (HTML)",
            report_html(data, ranked),
            "econano_scenario_report.html",
            "text/html",
            use_container_width=True,
        )
    else:
        st.info("👆 Enter scenario conditions above and select **Analyze scenario** to generate your comparison.")

# ------------------------- WHAT-IF SIMULATOR ------------------------
elif page == "What-if Simulator":
    st.markdown('<div class="section-kicker">PARAMETER EXPLORER</div>', unsafe_allow_html=True)
    st.title("⚙️ What-if Treatment Simulator")
    st.write("Explore how the demonstration score responds to selected scenario inputs.")
    c1, c2, c3 = st.columns(3)
    material = c1.selectbox("Nanomaterial", list(MATERIALS), key="sim_material")
    pollutant = c1.selectbox("Pollutant category", POLLUTANTS, key="sim_pollutant")
    concentration = c2.slider("Concentration (mg/L)", 1, 200, 50, key="sim_concentration")
    ph = c2.slider("Water pH", 2.0, 12.0, 7.0, 0.1, key="sim_ph")
    minutes = c3.slider("Contact time (min)", 5, 240, 60, 5, key="sim_minutes")

    # Corrected: removed accidental plain-text words that caused SyntaxError.
    current = score(material, pollutant, concentration, ph, minutes)
    st.metric("Illustrative screening score", f"{current:.1f}%")

    time_values = np.arange(5, 241, 5)
    fig_time = go.Figure(go.Scatter(
        x=time_values,
        y=[score(material, pollutant, concentration, ph, t) for t in time_values],
        mode="lines",
        line=dict(width=4, color="#087F75"),
        fill="tozeroy",
        fillcolor="rgba(8,127,117,0.12)",
        name="Illustrative score",
    ))
    fig_time.add_vline(
        x=minutes,
        line_dash="dash",
        line_color="#7256A8",
        annotation_text="Selected time",
    )
    fig_time.update_layout(
        title="Illustrative score versus contact time",
        xaxis_title="Contact time (minutes)",
        yaxis_title="Illustrative score (%)",
    )
    fig_time.update_yaxes(range=[0, 100])
    st.plotly_chart(plot_layout(fig_time), use_container_width=True)

    ph_values = np.round(np.arange(2, 12.1, .2), 1)
    fig_ph = px.line(
        x=ph_values,
        y=[score(material, pollutant, concentration, p, minutes) for p in ph_values],
        labels={"x": "Water pH", "y": "Illustrative score (%)"},
        title="Illustrative score versus pH",
    )
    fig_ph.update_traces(line=dict(width=4, color="#7256A8"))
    fig_ph.update_yaxes(range=[0, 100])
    st.plotly_chart(plot_layout(fig_ph), use_container_width=True)
    show_science_note(
        "These curves are produced by a demonstration heuristic, not fitted adsorption or kinetic data."
    )

# --------------------------- MATERIAL EXPLORER ----------------------
elif page == "Material Explorer":
    st.markdown('<div class="section-kicker">NANOMATERIAL KNOWLEDGE BASE</div>', unsafe_allow_html=True)
    st.title("🔬 Nanomaterial Explorer")
    material_name = st.selectbox("Choose a candidate material", list(MATERIALS), key="explorer_material")
    details = MATERIALS[material_name]
    st.markdown(
        f'<div class="hero"><div class="hero-kicker">{details["tag"]}</div>'
        f'<h1>{details["icon"]} {material_name}</h1>'
        f'<p>Potential research fit: {", ".join(details["fit"])}</p></div>',
        unsafe_allow_html=True,
    )
    st.write("")
    st.subheader("⚗️ Potential mechanism")
    st.markdown(f'<div class="info-card">{details["mechanism"]}</div>', unsafe_allow_html=True)
    a, b, c = st.columns(3)
    a.metric("🌱 Indicative green profile", f'{details["green"]}/5')
    b.metric("♻️ Indicative reusability", f'{details["reuse"]}/5')
    c.metric("💰 Relative cost score", f'{details["cost"]}/5')
    st.warning(f'**Research caution:** {details["caution"]}')
    st.subheader("Compare all candidate materials")
    comparison = pd.DataFrame([
        {
            "Material": n,
            "Potential fit": ", ".join(d["fit"]),
            "Green profile": d["green"],
            "Reusability": d["reuse"],
            "Relative cost": d["cost"],
        }
        for n, d in MATERIALS.items()
    ])
    st.dataframe(comparison, use_container_width=True, hide_index=True)
    show_science_note("The material ratings are indicative discussion values, not standardized measurements.")

# ----------------------------- AI COMPARISON -----------------------
elif page == "AI Comparison":
    st.markdown('<div class="section-kicker">TRANSPARENT DECISION SUPPORT DEMO</div>', unsafe_allow_html=True)
    st.title("🤖 Material Recommendation & Comparison")
    st.write("This prototype uses a transparent rule-based heuristic, not a trained machine-learning model.")
    a, b, c = st.columns(3)
    pollutant = a.selectbox("Pollutant category", POLLUTANTS, key="ai_pollutant")
    concentration = b.slider("Concentration (mg/L)", 1, 200, 50, key="ai_concentration")
    ph = c.slider("Water pH", 2.0, 12.0, 7.0, .1, key="ai_ph")
    minutes = st.slider("Contact time (min)", 5, 240, 60, 5, key="ai_minutes")
    ranked = compare(pollutant, concentration, ph, minutes)
    best = ranked.iloc[0]
    st.markdown(
        f'<div class="success-panel"><div class="section-kicker">TOP HEURISTIC CANDIDATE</div>'
        f'<h2>{MATERIALS[best["Material"]]["icon"]} {best["Material"]}</h2>'
        f'<p>{MATERIALS[best["Material"]]["mechanism"]}</p></div>',
        unsafe_allow_html=True,
    )
    st.subheader("Ranking and comparison")
    st.dataframe(ranked, use_container_width=True, hide_index=True)
    fig = px.bar(
        ranked,
        x="Material",
        y="Illustrative score (%)",
        color="Material",
        title="Rule-based candidate ranking",
        color_discrete_sequence=["#087F75", "#247BA0", "#7256A8", "#B7791F"],
    )
    fig.update_traces(textposition="outside")
    fig.update_layout(yaxis_range=[0, 108])
    st.plotly_chart(plot_layout(fig), use_container_width=True)
    st.warning(
        "Do not use this ranking to select a real treatment process without literature review, "
        "laboratory validation and safety assessment."
    )

# ---------------------------- SUSTAINABILITY ------------------------
elif page == "Sustainability":
    st.markdown('<div class="section-kicker">RESPONSIBLE MATERIAL THINKING</div>', unsafe_allow_html=True)
    st.title("🌱 Sustainability Dashboard")
    st.write("Indicative discussion scores only; these are not life-cycle assessment (LCA) results.")
    sustainability = pd.DataFrame([
        {"Material": n, "Green profile": d["green"], "Reusability": d["reuse"], "Relative cost": d["cost"]}
        for n, d in MATERIALS.items()
    ])
    melted = sustainability.melt(
        id_vars="Material",
        var_name="Dimension",
        value_name="Indicative score",
    )
    fig = px.bar(
        melted,
        x="Material",
        y="Indicative score",
        color="Dimension",
        barmode="group",
        title="Indicative sustainability discussion scores (1–5)",
        color_discrete_sequence=["#087F75", "#247BA0", "#7256A8"],
    )
    fig.update_layout(yaxis_range=[0, 5.5], yaxis_dtick=1)
    st.plotly_chart(plot_layout(fig, 430), use_container_width=True)
    st.subheader("🌍 Questions for a real sustainability assessment")
    questions = [
        ("⚡ Energy", "How much energy is needed for synthesis, illumination and treatment?"),
        ("🧪 Precursors", "Are the starting materials hazardous, scarce or resource-intensive?"),
        ("♻️ Recovery", "Can the material be recovered and reused without major performance loss?"),
        ("🐟 Ecotoxicity", "Could nanoparticles leach or affect aquatic organisms?"),
        ("🗑️ End of life", "How will regeneration waste and spent material be safely managed?"),
        ("🔄 Life cycle", "What are the impacts across synthesis, use, recovery and disposal?"),
    ]
    cols = st.columns(2)
    for i, (heading, body) in enumerate(questions):
        with cols[i % 2]:
            st.markdown(
                f'<div class="info-card"><b>{heading}</b><br>{body}</div>',
                unsafe_allow_html=True,
            )
            st.write("")
    st.info(
        "A material described as green is not automatically safe. "
        "Environmental performance needs evidence across its full life cycle."
    )

# ---------------------------- RESEARCH LIBRARY ---------------------
elif page == "Research Library":
    st.markdown('<div class="section-kicker">LEARN THE SCIENCE</div>', unsafe_allow_html=True)
    st.title("📚 Research Library")
    st.write("Short topic guides to help structure a literature review.")
    topics = {
        "☀️ Photocatalysis": "ZnO and TiO₂ are studied for light-assisted degradation of selected organic pollutants. Consider wavelength, intensity, catalyst loading, pH and water composition.",
        "🧲 Adsorption": "Biochar and functionalized magnetic materials are studied for uptake of contaminants. Surface area, pore structure, functional groups and competing ions matter.",
        "🧭 Magnetic separation": "Fe₃O₄ composites may offer magnetic recovery; recovery efficiency, particle stability and nanoparticle leaching need testing.",
        "🌿 Green synthesis": "Biological routes are researched as alternatives for nanoparticle synthesis. Extract composition, reproducibility, purification and waste generation matter.",
        "🐟 Environmental safety": "Assess residual nanoparticles, transformation products, regeneration waste and ecotoxicity, not just pollutant removal.",
    }
    for heading, body in topics.items():
        with st.expander(heading):
            st.write(body)
            st.caption(
                "Literature-review prompt: identify the material composition, experimental conditions, "
                "analytical method, controls and limitations in primary studies."
            )
    st.markdown("### 📑 Build a credible reference list")
    st.write(
        "For each primary paper, record the pollutant, nanomaterial, synthesis route, pH, dose, "
        "contact time, light conditions (if relevant), measured removal, reuse cycles and DOI."
    )
    st.warning(
        "Add verified primary papers and DOI links before treating this page as a formal bibliography. "
        "The app's scores are not published experimental findings."
    )

# ------------------------- ABOUT & LIMITATIONS ---------------------
else:
    st.markdown('<div class="section-kicker">PROJECT TRANSPARENCY</div>', unsafe_allow_html=True)
    st.title("ℹ️ About EcoNano AI")
    st.markdown(
        '<div class="hero"><div class="hero-kicker">Computational educational prototype</div>'
        '<h1>Research exploration, responsibly presented.</h1>'
        '<p>EcoNano AI explores nanomaterial-assisted water remediation through hypothetical scenarios, '
        'transparent heuristic comparisons and educational explanations.</p></div>',
        unsafe_allow_html=True,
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
    st.caption(
        f"EcoNano AI • Educational prototype • Report timestamp: {datetime.now():%d %b %Y}"
    )
