from __future__ import annotations

import html
import io
from datetime import datetime

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

st.set_page_config(
    page_title="EcoNano AI | Water Innovation Lab",
    page_icon="💧",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ======================= GROUNDWATER LOGIC =======================
# Plain pandas code: reference values, screening, report builder.
# No Streamlit calls in this block.
# ----------------------------------------------------------------------
# Units, names and default data
# ----------------------------------------------------------------------
UNITS = {
    "pH": "",
    "EC": "µS/cm",
    "TDS": "mg/L",
    "Calcium": "mg/L",
    "Magnesium": "mg/L",
    "Total Hardness": "mg/L as CaCO3",
    "Total Alkalinity": "mg/L as CaCO3",
    "Chloride": "mg/L",
    "Sulphate": "mg/L",
    "Iron": "mg/L",
    "Fluoride": "mg/L",
    "Nitrate": "mg/L",
    "Nitrite": "mg/L",
    "Sodium": "mg/L",
    "Potassium": "mg/L",
}

ALIASES = {
    "electrical conductivity": "EC",
    "conductivity": "EC",
    "total dissolved solids": "TDS",
    "sulfate": "Sulphate",
    "so4": "Sulphate",
    "hardness": "Total Hardness",
    "alkalinity": "Total Alkalinity",
}
CANONICAL = {name.lower(): name for name in UNITS}

# The five parameters the project looks at most closely.
FOCUS = ["Nitrate", "Nitrite", "Sulphate", "Sodium", "Total Hardness"]

_DEFAULT = {
    "Parameter": [
        "pH", "EC", "TDS", "Calcium", "Magnesium", "Total Hardness", "Total Alkalinity",
        "Chloride", "Sulphate", "Iron", "Fluoride", "Nitrate", "Nitrite", "Sodium", "Potassium",
    ],
    "Sample 1": [7.2, 358, 203, 36, 6.08, 115, 29, 93, 14, 0.02, 0.622, 1.29, 0.03, 31.55, np.nan],
    "Sample 2": [np.nan, np.nan, np.nan, 61.9, 27.1, 265, 236, np.nan, 27, np.nan, np.nan, 7.1, np.nan, 112.65, 7.020],
    "Sample 3": [np.nan, np.nan, np.nan, 56.62, 19.99, 189, 115, np.nan, 22, np.nan, np.nan, 0.12, 47, 5.790, 0.518],
    "Sample 4": [np.nan, np.nan, np.nan, 112, 54.4, 330, 289, np.nan, 110, np.nan, np.nan, 1.212, 112, 81.75, 3.598],
    "Sample 5": [np.nan, np.nan, np.nan, 89, 32, 202, 153, np.nan, 47, np.nan, np.nan, 0.63, 63, 16.46, 2.076],
}

DEFAULT_LABELS = {
    "Sample 1": "Sample 1",
    "Sample 2": "Administrative/Emergency",
    "Sample 3": "Private",
    "Sample 4": "Government",
    "Sample 5": "Rural Community",
}


def load_default() -> pd.DataFrame:
    """The five Sargodha samples from the Colab notebook."""
    return pd.DataFrame(_DEFAULT).set_index("Parameter")


def default_reference() -> pd.DataFrame:
    """Reference values used for screening. The user can edit every row in the app."""
    rows = [
        ("pH", 6.5, 8.5, "WHO and Pakistan NSDWQ acceptable range"),
        ("TDS", np.nan, 1000, "WHO and Pakistan NSDWQ"),
        ("Total Hardness", np.nan, 500, "Pakistan NSDWQ, as CaCO3"),
        ("Chloride", np.nan, 250, "Taste threshold (WHO, NSDWQ)"),
        ("Sulphate", np.nan, 250, "Taste threshold, commonly cited"),
        ("Iron", np.nan, 0.3, "Taste and staining (WHO)"),
        ("Fluoride", np.nan, 1.5, "WHO health-based guideline"),
        ("Nitrate", np.nan, 50, "WHO health-based guideline, expressed as NO3"),
        ("Nitrite", np.nan, 3, "WHO short-term health-based value, expressed as NO2"),
        ("Sodium", np.nan, 200, "Taste threshold (WHO, NSDWQ)"),
    ]
    return pd.DataFrame(rows, columns=["Parameter", "Lower limit", "Upper limit", "Basis"])


EXTRA_TESTS = [
    "Arsenic",
    "Microbiological indicators (E. coli or thermotolerant coliforms)",
]

# ----------------------------------------------------------------------
# Small helpers
# ----------------------------------------------------------------------
def unit_for(parameter: str) -> str:
    return UNITS.get(parameter, "mg/L" if parameter not in UNITS else "")


def normalise_name(name) -> str:
    text = " ".join(str(name).split())
    key = text.lower()
    return ALIASES.get(key) or CANONICAL.get(key) or text


def label_text(sample: str, labels: dict | None = None) -> str:
    """Sample name with its location, for tables and sentences."""
    label = (labels or {}).get(sample, "")
    if label and label != sample:
        return f"{sample} ({label})"
    return sample


def chart_label(sample: str, labels: dict | None = None) -> str:
    """Sample name with its location on a second line, for chart axes."""
    label = (labels or {}).get(sample, "")
    if label and label != sample:
        return f"{sample}<br>{label}"
    return sample


def _join(items) -> str:
    items = [str(i) for i in items]
    if len(items) <= 1:
        return "".join(items)
    return ", ".join(items[:-1]) + " and " + items[-1]


def _with_unit(value: float, unit: str) -> str:
    return f"{value:g} {unit}".strip()


def value_range(df: pd.DataFrame, parameter: str, labels: dict | None = None):
    """(lowest value, its sample, highest value, its sample) or None when fewer than two values exist."""
    if parameter not in df.index:
        return None
    values = df.loc[parameter].dropna()
    if len(values) < 2:
        return None
    return (
        float(values.min()), label_text(values.idxmin(), labels),
        float(values.max()), label_text(values.idxmax(), labels),
    )


# ----------------------------------------------------------------------
# Reading and cleaning tables
# ----------------------------------------------------------------------
def _unique(names):
    seen: dict[str, int] = {}
    result = []
    for name in names:
        count = seen.get(name, 0)
        seen[name] = count + 1
        result.append(name if count == 0 else f"{name} ({count + 1})")
    return result


def clean_table(table: pd.DataFrame):
    """Standardise parameter names, force numbers, return (table, number of cells turned into missing)."""
    out = table.copy()
    out.index = [normalise_name(i) if pd.notna(i) else "" for i in out.index]
    out = out[out.index != ""]
    out = out[~out.index.duplicated(keep="first")]
    out.columns = _unique([str(c).strip() for c in out.columns])
    had_value = out.notna()
    out = out.apply(pd.to_numeric, errors="coerce")
    skipped = int((had_value & out.isna()).sum().sum())
    out.index.name = "Parameter"
    return out, skipped


def read_results(uploaded, samples_in_rows: bool = False):
    """Read an uploaded CSV or Excel file. Returns (table, cells treated as missing)."""
    if hasattr(uploaded, "seek"):
        uploaded.seek(0)
    name = getattr(uploaded, "name", "").lower()
    raw = pd.read_excel(uploaded) if name.endswith((".xlsx", ".xls")) else pd.read_csv(uploaded)
    if raw.shape[1] < 2 or raw.shape[0] < 1:
        raise ValueError("the file needs a first column of names and at least one more column of values.")
    raw = raw.set_index(raw.columns[0])
    if samples_in_rows:
        raw = raw.T
    table, skipped = clean_table(raw)
    unnamed = [c for c in table.columns if c.startswith("Unnamed") and table[c].isna().all()]
    table = table.drop(columns=unnamed)
    table = table.dropna(how="all")
    if table.empty:
        raise ValueError("no numeric values were found. Check the file layout setting.")
    return table, skipped


# ----------------------------------------------------------------------
# Reference values and screening
# ----------------------------------------------------------------------
def _reference_index(reference: pd.DataFrame) -> pd.DataFrame:
    ref = reference.dropna(subset=["Parameter"]).copy()
    ref["Parameter"] = ref["Parameter"].map(normalise_name)
    ref = ref.drop_duplicates("Parameter").set_index("Parameter")
    for column in ("Lower limit", "Upper limit"):
        ref[column] = pd.to_numeric(ref[column], errors="coerce")
    if "Basis" not in ref.columns:
        ref["Basis"] = ""
    return ref


def reference_limits(parameter: str, reference: pd.DataFrame):
    """(lower, upper) reference values for a parameter, with None where none is set."""
    ref = _reference_index(reference)
    if parameter not in ref.index:
        return None, None
    low, high = ref.at[parameter, "Lower limit"], ref.at[parameter, "Upper limit"]
    return (None if pd.isna(low) else float(low)), (None if pd.isna(high) else float(high))


def reference_text(parameter: str, reference: pd.DataFrame) -> str:
    low, high = reference_limits(parameter, reference)
    if low is None and high is None:
        return ""
    ref = _reference_index(reference)
    basis = str(ref.at[parameter, "Basis"]) if pd.notna(ref.at[parameter, "Basis"]) else ""
    if low is not None and high is not None:
        limit = f"{low:g} to {high:g}"
    elif high is not None:
        limit = f"up to {high:g}"
    else:
        limit = f"at least {low:g}"
    unit = unit_for(parameter)
    text = f"Reference value used: {limit} {unit}".strip()
    return f"{text} ({basis})" if basis else text


def screen(df: pd.DataFrame, reference: pd.DataFrame, labels: dict | None = None) -> pd.DataFrame:
    """Compare each reported value with the reference values."""
    ref = _reference_index(reference)
    rows = []
    for parameter in df.index:
        if parameter not in ref.index:
            continue
        low, high = ref.at[parameter, "Lower limit"], ref.at[parameter, "Upper limit"]
        for sample, value in df.loc[parameter].items():
            if pd.isna(value):
                continue
            finding, detail = None, ""
            if pd.notna(high) and high > 0 and value > 10 * high:
                finding = "Check the entry"
                detail = (
                    f"{value:g} is {value / high:.0f} times the reference value of {high:g}. "
                    "Confirm the unit, dilution factor and transcription before interpreting it."
                )
            elif pd.notna(high) and value > high:
                finding, detail = "Above reference value", f"Reference value {high:g}"
            elif pd.notna(low) and value < low:
                finding, detail = "Below reference value", f"Reference value {low:g}"
            if finding:
                rows.append({
                    "Sample": label_text(sample, labels),
                    "Parameter": parameter,
                    "Value": float(value),
                    "Unit": unit_for(parameter),
                    "Finding": finding,
                    "Detail": detail,
                })
    return pd.DataFrame(rows, columns=["Sample", "Parameter", "Value", "Unit", "Finding", "Detail"])


def spread(df: pd.DataFrame, labels: dict | None = None, ratio: float = 10.0) -> pd.DataFrame:
    """Parameters whose highest value is at least `ratio` times the lowest (three or more values needed)."""
    rows = []
    for parameter in df.index:
        values = df.loc[parameter].dropna()
        if len(values) < 3 or values.min() <= 0:
            continue
        factor = values.max() / values.min()
        if factor >= ratio:
            rows.append({
                "Parameter": parameter,
                "Lowest": float(values.min()),
                "Lowest in": label_text(values.idxmin(), labels),
                "Highest": float(values.max()),
                "Highest in": label_text(values.idxmax(), labels),
                "Highest / lowest": round(float(factor), 1),
            })
    return pd.DataFrame(rows, columns=["Parameter", "Lowest", "Lowest in", "Highest", "Highest in", "Highest / lowest"])


# Milligrams per milliequivalent for the ionic balance.
_EQUIVALENT_WEIGHT = {
    "Calcium": 20.04, "Magnesium": 12.15, "Sodium": 22.99, "Potassium": 39.10,
    "Sulphate": 48.03, "Chloride": 35.45, "Nitrate": 62.00,
}
_ALKALINITY_EQUIVALENT_WEIGHT = 50.04  # mg/L as CaCO3 per meq/L
_CATIONS = ["Calcium", "Magnesium", "Sodium", "Potassium"]
_ANIONS = ["Total Alkalinity", "Sulphate", "Chloride", "Nitrate"]


def ionic_balance(df: pd.DataFrame, labels: dict | None = None) -> pd.DataFrame:
    """Cation-anion balance in percent. Alkalinity is treated as bicarbonate and nitrate as NO3."""
    rows = []
    for sample in df.columns:
        missing = [p for p in _CATIONS + _ANIONS if p not in df.index or pd.isna(df.at[p, sample])]
        if missing:
            rows.append({
                "Sample": label_text(sample, labels),
                "Balance (%)": np.nan,
                "Missing for the calculation": ", ".join(missing),
            })
            continue
        cations = sum(df.at[p, sample] / _EQUIVALENT_WEIGHT[p] for p in _CATIONS)
        anions = df.at["Total Alkalinity", sample] / _ALKALINITY_EQUIVALENT_WEIGHT + sum(
            df.at[p, sample] / _EQUIVALENT_WEIGHT[p] for p in _ANIONS if p != "Total Alkalinity"
        )
        rows.append({
            "Sample": label_text(sample, labels),
            "Balance (%)": round(float((cations - anions) / (cations + anions) * 100), 1),
            "Missing for the calculation": "",
        })
    return pd.DataFrame(rows, columns=["Sample", "Balance (%)", "Missing for the calculation"])


def coverage_table(df: pd.DataFrame, labels: dict | None = None) -> pd.DataFrame:
    marks = np.where(df.notna(), "measured", "missing")
    table = pd.DataFrame(marks, index=df.index, columns=[label_text(c, labels) for c in df.columns])
    return table


def data_gaps(df: pd.DataFrame, labels: dict | None = None) -> dict:
    """Missing measurements, grouped so parameters with the same gap appear together."""
    n = df.shape[1]
    groups: dict[tuple, list] = {}
    empty = []
    for parameter in df.index:
        missing = tuple(s for s in df.columns if pd.isna(df.at[parameter, s]))
        if len(missing) == n:
            empty.append(parameter)
        elif missing:
            groups.setdefault(missing, []).append(parameter)
    partial = [(params, [label_text(s, labels) for s in missing]) for missing, params in groups.items()]
    reference_names = list(default_reference()["Parameter"])
    absent = [p for p in reference_names if p not in df.index] + empty
    return {"partial": partial, "absent": absent, "extra": EXTRA_TESTS}


def summary_stats(df: pd.DataFrame) -> pd.DataFrame:
    t = df.T
    out = pd.DataFrame({
        "Unit": pd.Series([unit_for(p) for p in df.index], index=df.index),
        "n": t.count(),
        "Mean": t.mean(),
        "Std dev": t.std(),
        "Min": t.min(),
        "Median": t.median(),
        "Max": t.max(),
    })
    out.index.name = "Parameter"
    return out.round(3)


def matrix_table(df: pd.DataFrame, labels: dict | None = None) -> pd.DataFrame:
    """Water-matrix parameters that affect nanomaterial experiments, one row per sample."""
    wanted = ["pH", "TDS", "Total Alkalinity", "Chloride", "Sulphate", "Nitrate", "Total Hardness"]
    present = [p for p in wanted if p in df.index]
    table = df.loc[present].T
    table.index = [label_text(s, labels) for s in table.index]
    table.columns = [f"{p} ({unit_for(p)})" if unit_for(p) else p for p in table.columns]
    return table


# ----------------------------------------------------------------------
# Written output
# ----------------------------------------------------------------------
def observations(df: pd.DataFrame, labels: dict | None = None, reference: pd.DataFrame | None = None) -> list[str]:
    reference = default_reference() if reference is None else reference
    notes: list[str] = []
    n = df.shape[1]
    counts = df.notna().sum(axis=1)
    notes.append(f"{int((counts == n).sum())} of {len(df)} parameters have a value for every sample.")

    single = [p for p in df.index if counts[p] == 1 and n > 1]
    if single:
        verb = "was" if len(single) == 1 else "were"
        pronoun = "it" if len(single) == 1 else "them"
        notes.append(f"{_join(single)} {verb} reported for one sample only, so locations cannot be compared for {pronoun}.")

    for parameter in FOCUS:
        span = value_range(df, parameter, labels)
        if span:
            low, low_sample, high, high_sample = span
            unit = unit_for(parameter)
            notes.append(
                f"{parameter} is highest in {high_sample} ({_with_unit(high, unit)}) "
                f"and lowest in {low_sample} ({_with_unit(low, unit)})."
            )

    findings = screen(df, reference, labels)
    for kind, word in (("Above reference value", "above"), ("Below reference value", "below")):
        part = findings[findings["Finding"] == kind]
        if not part.empty:
            groups = part.groupby("Parameter", sort=False)["Sample"].apply(list)
            text = "; ".join(f"{p}: {_join(s)}" for p, s in groups.items())
            notes.append(f"Reported values {word} the reference values used. {text}.")
    check = findings[findings["Finding"] == "Check the entry"]
    if not check.empty:
        groups = check.groupby("Parameter", sort=False)["Sample"].apply(list)
        text = "; ".join(f"{p}: {_join(s)}" for p, s in groups.items())
        notes.append(
            f"Some entries are more than ten times the reference value. {text}. "
            "Confirm the unit, dilution factor and transcription with the laboratory before drawing conclusions from them."
        )

    wide = spread(df, labels)
    if not wide.empty:
        text = ", ".join(f"{r['Parameter']} ({r['Highest / lowest']:.0f}-fold)" for _, r in wide.iterrows())
        notes.append(f"The highest value is at least ten times the lowest for: {text}.")

    balance = ionic_balance(df, labels)
    computed = balance.dropna(subset=["Balance (%)"])
    if computed.empty:
        missing = sorted({m for cell in balance["Missing for the calculation"] for m in cell.split(", ") if m})
        notes.append(
            "The ionic balance could not be calculated because each sample lacks at least one required "
            f"measurement ({_join(missing)})."
        )
    else:
        off = computed[computed["Balance (%)"].abs() > 5]
        if off.empty:
            notes.append("The ionic balance is within plus or minus 5 percent for every sample where it could be calculated.")
        else:
            notes.append(
                f"The ionic balance is outside plus or minus 5 percent for {_join(list(off['Sample']))}, "
                "which points to a missing ion or a measurement error."
            )
    return notes


MATERIAL_NOTES = {
    "ZnO": {
        "application": "Photocatalytic degradation of selected organic pollutants.",
        "limits": [
            "ZnO can dissolve and release zinc, especially at acidic or strongly alkaline pH, so zinc in the treated water needs to be measured.",
            "Dissolved ions such as chloride, sulphate and nitrate can adsorb on the surface, and bicarbonate can react with the radicals that drive photocatalysis.",
            "Nanoparticles left in the water are a separate concern. Recovery or immobilisation on a support has to be part of the design.",
        ],
    },
    "TiO₂": {
        "application": "Photocatalytic water treatment.",
        "limits": [
            "Many forms of TiO₂ need UV light unless they are modified, so the light source and reactor design decide much of the result.",
            "Bicarbonate, chloride and other dissolved ions can change the reaction rate, so results from pure water may not carry over to groundwater.",
            "Suspended nanopowder is hard to recover. Immobilised catalyst or a separation step has to be planned.",
        ],
    },
    "Fe₃O₄": {
        "application": "Magnetic separation and potential water-treatment applications, for example as an adsorbent or as a support for other materials.",
        "limits": [
            "Uptake depends on pH, surface chemistry and the target contaminant. Competing ions can reduce it.",
            "Magnetite can oxidise over time, which changes its surface and magnetic properties. Iron release should be measured.",
            "Magnetic recovery has to be tested for efficiency in the real water, including how much material is left behind.",
        ],
    },
}


def material_context(name: str, df: pd.DataFrame, labels: dict | None = None) -> list[str]:
    """Sentences that tie a material to the measured water chemistry."""
    lines = []
    if name in ("ZnO", "TiO₂"):
        alk = value_range(df, "Total Alkalinity", labels)
        if alk:
            low, low_s, high, high_s = alk
            lines.append(
                f"Alkalinity is {low:g} mg/L as CaCO3 in {low_s} and {high:g} mg/L as CaCO3 in {high_s}. "
                "Bicarbonate can slow photocatalysis, so the same material may behave differently across these waters. "
                "A test in both would show how large the effect is."
            )
    if name == "Fe₃O₄":
        sulphate = value_range(df, "Sulphate", labels)
        hardness = value_range(df, "Total Hardness", labels)
        if sulphate:
            low, low_s, high, high_s = sulphate
            lines.append(
                f"Sulphate is {low:g} mg/L in {low_s} and {high:g} mg/L in {high_s}. "
                "Competing ions can change adsorption on iron oxide, so uptake measured in deionised water may differ here."
            )
        if hardness:
            low, low_s, high, high_s = hardness
            lines.append(
                f"Total hardness is {low:g} mg/L as CaCO3 in {low_s} and {high:g} mg/L as CaCO3 in {high_s}, "
                "which gives a contrast in calcium and magnesium for adsorption tests."
            )
    return lines


def research_directions(df: pd.DataFrame, labels: dict | None = None) -> list[str]:
    items = []
    alk = value_range(df, "Total Alkalinity", labels)
    if alk:
        low, low_s, high, high_s = alk
        items.append(
            f"Alkalinity is lowest in {low_s} ({low:g} mg/L as CaCO3) and highest in {high_s} ({high:g} mg/L as CaCO3). "
            "Running the same photocatalytic test with ZnO or TiO₂ in one of each would show how much bicarbonate changes performance."
        )
    items.append(
        "Add a model organic pollutant, such as a dye, to each groundwater sample and to deionised water, then run the same test "
        "with each nanomaterial. The difference between the two waters is the matrix effect."
    )
    items.append("Measure zinc, titanium or iron in the treated water to check whether the material dissolves or leaches.")
    sulphate = value_range(df, "Sulphate", labels)
    if sulphate:
        low, low_s, high, high_s = sulphate
        items.append(
            f"Sulphate is {low:g} mg/L in {low_s} and {high:g} mg/L in {high_s}. "
            "This contrast suits a test of competing ions on Fe₃O₄ with one defined target ion."
        )
    items.append(
        "Choose a defined target contaminant first. The major ions in this dataset (calcium, magnesium, sodium, sulphate and similar) "
        "are not what ZnO, TiO₂ or Fe₃O₄ are mainly studied for removing, so a nanomaterial study would need a target such as an "
        "organic pollutant or a specific metal ion in the water."
    )
    items.append(
        "Include a conventional treatment such as reverse osmosis or ion exchange as a reference case, so the benefit of the "
        "nanomaterial is measured."
    )
    return items


# ----------------------------------------------------------------------
# Report
# ----------------------------------------------------------------------
_REPORT_CSS = """
body{font-family:Arial,Helvetica,sans-serif;margin:0;background:#f1f5f9;color:#172b4d;line-height:1.5}
.page{max-width:1100px;margin:0 auto;padding:32px}
.hero{background:#dcebfa;border:2px solid #a8c5e2;border-radius:18px;padding:26px 30px;margin-bottom:24px}
.hero h1{margin:0 0 6px 0;color:#12345a}
h2{color:#12345a;border-bottom:2px solid #b8c7d8;padding-bottom:4px;margin-top:34px}
h3{color:#12345a;margin-bottom:4px}
table.data{border-collapse:collapse;background:#fff;font-size:14px}
table.data th,table.data td{border:1px solid #b8c7d8;padding:6px 10px;text-align:right}
table.data th{background:#dceafa}
table.data td:first-child,table.data th:first-child{text-align:left}
.note{background:#e8f1fb;border:2px solid #7fa6cf;border-left:6px solid #12345a;border-radius:10px;padding:12px 16px;color:#12345a;font-weight:600}
.scroll{overflow-x:auto}
"""


def build_report(df: pd.DataFrame, labels: dict | None, reference: pd.DataFrame, figures: list) -> bytes:
    """Return the groundwater assessment report as UTF-8 HTML. `figures` is a list of (title, html) pairs."""
    esc = html.escape
    labels = labels or {}
    findings = screen(df, reference, labels)
    wide = spread(df, labels)
    balance = ionic_balance(df, labels)
    gaps = data_gaps(df, labels)
    notes = observations(df, labels, reference)
    directions = research_directions(df, labels)
    stats = summary_stats(df)

    shown = df.copy()
    shown.insert(0, "Unit", [unit_for(p) for p in shown.index])
    shown.columns = ["Unit"] + [label_text(c, labels) for c in df.columns]

    def table(frame, index=True):
        return (
            '<div class="scroll">'
            + frame.to_html(index=index, na_rep="not measured", border=0,
                            float_format=lambda v: f"{v:g}", classes="data")
            + "</div>"
        )

    def bullets(items):
        return "<ul>" + "".join(f"<li>{esc(str(i))}</li>" for i in items) + "</ul>"

    gap_lines = [
        f"{_join(params)}: missing for {_join(samples)}." for params, samples in gaps["partial"]
    ]
    if gaps["absent"]:
        gap_lines.append(f"Not in the data: {_join(gaps['absent'])}.")
    gap_lines.append(
        f"Usually part of a standards-based drinking-water check but not covered here: {_join(gaps['extra'])}."
    )

    parts = [
        "<!doctype html><html><head><meta charset='utf-8'><title>Groundwater assessment report</title>",
        f"<style>{_REPORT_CSS}</style></head><body><div class='page'>",
        "<div class='hero'><h1>Groundwater Assessment Report</h1>",
        f"<div>EcoNano AI | {df.shape[1]} samples, {df.shape[0]} parameters | Generated {datetime.now():%d %b %Y %H:%M}</div></div>",
        "<div class='note'>This report describes the values that were entered or uploaded. It compares them with editable "
        "reference values and lists gaps. It does not state whether the water is safe to drink, which needs a full set of "
        "measurements, the standard that applies to the intended use and laboratory quality control.</div>",
        "<h2>Sample comparison</h2>", table(shown),
        "<h2>Statistical summary</h2>", table(stats),
    ]
    if figures:
        parts.append("<h2>Charts</h2>")
        for title, fragment in figures:
            parts.append(f"<h3>{esc(title)}</h3>{fragment}")
    parts.append("<h2>Screening against reference values</h2>")
    parts.append(table(findings, index=False) if not findings.empty else "<p>No reported value falls outside the reference values used.</p>")
    if not wide.empty:
        parts += ["<h3>Large differences between samples</h3>", table(wide, index=False)]
    parts += ["<h3>Ionic balance</h3>", table(balance, index=False)]
    parts += ["<h2>Data gaps</h2>", bullets(gap_lines)]
    parts += ["<h2>Preliminary observations</h2>", bullets(notes)]
    parts += ["<h2>Possible remediation research directions</h2>", bullets(directions)]
    ref = _reference_index(reference).reset_index()
    parts += ["<h2>Reference values used</h2>", table(ref, index=False)]
    parts.append("</div></body></html>")
    return "".join(parts).encode("utf-8")

def hardness_class(value: float):
    """USGS-style hardness classes (mg/L as CaCO3) with a card colour."""
    if value <= 60:
        return "Soft", "#247BA0"
    if value <= 120:
        return "Moderately hard", "#087F75"
    if value <= 180:
        return "Hard", "#7256A8"
    return "Very hard", "#A21CAF"


def dominant_cation(df: pd.DataFrame, sample: str):
    """Which major cation has the largest equivalent concentration (sodium includes potassium when reported)."""
    needed = ["Calcium", "Magnesium", "Sodium"]
    if any(p not in df.index or pd.isna(df.at[p, sample]) for p in needed):
        return None
    meq = {
        "Calcium": df.at["Calcium", sample] / 20.04,
        "Magnesium": df.at["Magnesium", sample] / 12.15,
        "Sodium": df.at["Sodium", sample] / 22.99,
    }
    if "Potassium" in df.index and pd.notna(df.at["Potassium", sample]):
        meq["Sodium"] += df.at["Potassium", sample] / 39.10
    return f"{max(meq, key=meq.get)}-dominant"


def sample_profile(df: pd.DataFrame, sample: str, labels: dict | None = None) -> dict:
    column = df[sample]
    hardness = column.get("Total Hardness", np.nan)
    alkalinity = column.get("Total Alkalinity", np.nan)
    name, colour = hardness_class(hardness) if pd.notna(hardness) else (None, "#12345A")
    return {
        "title": label_text(sample, labels),
        "hardness_class": name,
        "colour": colour,
        "type": dominant_cation(df, sample),
        "hardness": None if pd.isna(hardness) else float(hardness),
        "alkalinity": None if pd.isna(alkalinity) else float(alkalinity),
        "reported": int(column.notna().sum()),
        "total": len(df),
    }


# ======================= END GROUNDWATER LOGIC =======================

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
    color: #066B63 !important;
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

/* ALERTS: one high-contrast style for every message box */
[data-testid="stAlert"],
[data-testid="stSidebar"] [data-testid="stAlert"] {
    background: #E8F1FB !important;
    border: 2px solid #7FA6CF !important;
    border-left: 6px solid #12345A !important;
    border-radius: 12px !important;
}

[data-testid="stAlert"] *,
[data-testid="stSidebar"] [data-testid="stAlert"] * {
    color: #12345A !important;
    font-weight: 600;
}

/* SIDEBAR STATUS BADGE */
.status-pill {
    display: inline-block;
    padding: 0.45rem 0.9rem;
    border-radius: 999px;
    background: #087F75 !important;
    font-weight: 800;
    letter-spacing: 0.3px;
}

[data-testid="stSidebar"] .status-pill,
[data-testid="stSidebar"] .status-pill * {
    color: #FFFFFF !important;
}

/* EXPANDERS, FILE UPLOADER, TABLE EDITOR */
[data-testid="stExpander"] {
    background: #FFFFFF !important;
    border: 2px solid #B8C7D8 !important;
    border-radius: 12px !important;
}

[data-testid="stExpander"] summary,
[data-testid="stExpander"] summary * {
    color: #12345A !important;
    font-weight: 700 !important;
}

[data-testid="stFileUploaderDropzone"] {
    background: #FFFFFF !important;
    border: 2px dashed #64748B !important;
}

[data-testid="stFileUploaderDropzone"] * {
    color: #172B4D !important;
}

/* ANIMATED HERO */
@keyframes flow {
    0% { background-position: 0% 50%; }
    50% { background-position: 100% 50%; }
    100% { background-position: 0% 50%; }
}

@keyframes drift {
    0% { transform: translateY(0); }
    50% { transform: translateY(-12px); }
    100% { transform: translateY(0); }
}

.hero-animated {
    position: relative;
    overflow: hidden;
    padding: 2.4rem;
    border-radius: 22px;
    border: 2px solid #0B526F;
    background: linear-gradient(120deg, #0B3C5D, #087F75, #247BA0, #0B3C5D);
    background-size: 300% 300%;
    animation: flow 16s ease infinite;
    box-shadow: 0 10px 26px rgba(18,52,90,0.25);
}

.hero-animated h1,
.hero-animated p,
.hero-animated .hero-kicker {
    color: #FFFFFF !important;
    position: relative;
    z-index: 2;
}

.hero-animated h1 { font-size: clamp(2.4rem, 5vw, 4rem); }

.drop {
    position: absolute;
    font-size: 2.2rem;
    opacity: 0.9;
    animation: drift 4s ease-in-out infinite;
    z-index: 1;
}

/* STAT AND SAMPLE CARDS */
.stat-card {
    background: #FFFFFF !important;
    border: 2px solid #B8C7D8;
    border-top: 6px solid var(--accent, #087F75);
    border-radius: 16px;
    padding: 1rem 1.2rem;
    box-shadow: 0 6px 16px rgba(18,52,90,0.08);
    transition: transform 0.2s ease;
}

.stat-card:hover { transform: translateY(-4px); }

.stat-card .num {
    font-size: 2.1rem;
    font-weight: 800;
    color: #12345A !important;
    line-height: 1.1;
}

.stat-card .lbl {
    font-weight: 700;
    color: #334155 !important;
}

.sample-card {
    background: #FFFFFF !important;
    border: 2px solid #B8C7D8;
    border-radius: 18px;
    overflow: hidden;
    box-shadow: 0 8px 20px rgba(18,52,90,0.10);
    margin-bottom: 1rem;
}

.sample-card .top {
    padding: 0.9rem 1.1rem;
    background: var(--accent, #087F75);
}

.sample-card .top, .sample-card .top * { color: #FFFFFF !important; font-weight: 800; }

.sample-card .body { padding: 0.9rem 1.1rem; }

.sample-card .body, .sample-card .body * { color: #172B4D !important; }

.sample-card .chip {
    display: inline-block;
    margin: 0.2rem 0.3rem 0.2rem 0;
    padding: 0.2rem 0.7rem;
    border-radius: 999px;
    background: #E8F1FB !important;
    border: 1px solid #7FA6CF;
    font-weight: 700;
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
    <p style="background:#e8f1fb;color:#12345a;border:2px solid #7fa6cf;padding:14px;border-radius:8px"><b>Important limitation:</b>
    Scores are demonstration heuristic outputs, not experimental data or validated AI predictions.
    They do not establish actual removal efficiency or drinking-water safety.</p></body></html>""".encode("utf-8")




def material_cards():
    cols = st.columns(4)
    for col, (name, d) in zip(cols, MATERIALS.items()):
        with col:
            st.markdown(
                f'<div class="feature-card"><div style="font-size:1.7rem">{d["icon"]}</div>'
                f'<h3>{name}</h3><p>{d["tag"]}</p></div>',
                unsafe_allow_html=True,
            )



# ------------------------ GROUNDWATER HELPERS -----------------------
GW_COLORS = ["#087F75", "#247BA0", "#7256A8", "#E11D48", "#C2410C", "#475569", "#BE185D", "#4D7C0F"]


def gw_set(table):
    """Store a cleaned results table and make sure every sample has a label."""
    st.session_state["gw_df"] = table
    labels = st.session_state.setdefault("gw_labels", {})
    for sample in table.columns:
        labels.setdefault(sample, sample)
    st.session_state["gw_data_ver"] = st.session_state.get("gw_data_ver", 0) + 1


def gw_ensure():
    """Return (results table, sample labels, reference values), loading the Sargodha data on first use."""
    if "gw_df" not in st.session_state:
        st.session_state["gw_labels"] = dict(DEFAULT_LABELS)
        gw_set(load_default())
    if "gw_reference" not in st.session_state:
        st.session_state["gw_reference"] = default_reference()
    return st.session_state["gw_df"], st.session_state["gw_labels"], st.session_state["gw_reference"]


def committed_editor(name, frame, apply_label, **kwargs):
    """Editable table whose changes are stored only when the apply button is selected.

    Returns the edited table on the run where the button is pressed, otherwise None.
    Keeping the input fixed between applies avoids Streamlit losing edits when pages change.
    """
    version = st.session_state.get(f"{name}_ver", 0)
    edited = st.data_editor(frame, key=f"{name}_editor_{version}", **kwargs)
    if st.button(apply_label, key=f"{name}_apply_{version}"):
        st.session_state[f"{name}_ver"] = version + 1
        return edited
    return None


def gw_bar(df, parameter, labels, reference):
    values = df.loc[parameter].dropna()
    unit = unit_for(parameter)
    frame = pd.DataFrame({
        "Sample": [chart_label(s, labels) for s in values.index],
        "Value": values.values,
    })
    fig = px.bar(
        frame, x="Sample", y="Value", color="Sample", text="Value",
        color_discrete_sequence=GW_COLORS, title=f"{parameter} in the selected samples",
    )
    fig.update_traces(textposition="outside", texttemplate="%{y:g}")
    fig.update_layout(
        showlegend=False,
        xaxis_title="Sampling location",
        yaxis_title=f"{parameter} ({unit})" if unit else parameter,
    )
    top = float(values.max())
    low, high = reference_limits(parameter, reference)
    for limit, side in ((low, "lower"), (high, "upper")):
        # Draw a reference line only when it sits close enough to the data to keep the bars readable.
        if limit is not None and limit <= 3 * max(top, 1e-9):
            fig.add_hline(
                y=limit, line_dash="dash", line_color="#BE123C",
                annotation_text=f"Reference value ({side}) {limit:g}", annotation_position="top left",
            )
            top = max(top, limit)
    fig.update_yaxes(range=[0, (top if top > 0 else 1) * 1.2])
    return plot_layout(fig, 420)


def gw_grouped(df, parameters, labels):
    frame = df.loc[parameters].T
    frame.index = [chart_label(s, labels) for s in frame.index]
    frame.index.name = "Sample"
    long = frame.reset_index().melt(id_vars="Sample", var_name="Parameter", value_name="Value").dropna()
    fig = px.bar(
        long, x="Sample", y="Value", color="Parameter", barmode="group",
        color_discrete_sequence=GW_COLORS, title="Selected parameters by sample",
    )
    fig.update_layout(xaxis_title="Sampling location", yaxis_title="Reported value (units differ by parameter)")
    return plot_layout(fig, 430)


def gw_heatmap(df, labels):
    rows = df.loc[df.notna().sum(axis=1) >= 2]
    if rows.empty:
        return None
    low, high = rows.min(axis=1), rows.max(axis=1)
    span = (high - low).replace(0, np.nan)
    scaled = rows.sub(low, axis=0).div(span, axis=0)
    scaled.columns = [chart_label(c, labels) for c in scaled.columns]
    fig = px.imshow(
        scaled, text_auto=".2f", color_continuous_scale="YlGnBu", zmin=0, zmax=1, aspect="auto",
        labels=dict(color="Relative value"), title="Relative value of each parameter across samples",
    )
    fig.update_xaxes(side="top")
    return plot_layout(fig, max(420, 42 * len(scaled) + 150))


def gw_radar(df, labels):
    axes = [
        p for p in ("Calcium", "Magnesium", "Sodium", "Total Hardness", "Total Alkalinity", "Sulphate")
        if p in df.index and df.loc[p].notna().all() and df.loc[p].max() > 0
    ]
    if len(axes) < 3 or df.shape[1] < 2:
        return None
    fig = go.Figure()
    for i, sample in enumerate(df.columns):
        values = [float(df.at[p, sample] / df.loc[p].max()) for p in axes]
        fig.add_trace(go.Scatterpolar(
            r=values + values[:1], theta=axes + axes[:1], fill="toself", opacity=0.55,
            name=label_text(sample, labels), line=dict(color=GW_COLORS[i % len(GW_COLORS)], width=3),
        ))
    fig.update_layout(
        title="Major-ion profile (each axis is scaled so the highest sample equals 1)",
        polar=dict(radialaxis=dict(range=[0, 1], tickfont=dict(color="#26364A"))),
    )
    return plot_layout(fig, 520)


def gw_corr(df):
    usable = df.loc[df.notna().sum(axis=1) >= 3]
    if len(usable) < 2 or df.shape[1] < 3:
        return None
    corr = usable.T.corr(method="pearson", min_periods=3)
    fig = px.imshow(
        corr, text_auto=".2f", color_continuous_scale="RdBu_r", zmin=-1, zmax=1, aspect="auto",
        labels=dict(color="Pearson r"), title="Pearson correlation between parameters",
    )
    return plot_layout(fig, 560)


def gw_report_figures(df, labels, reference):
    """Charts for the report as (title, html) pairs. The first one loads Plotly from a CDN for the whole file."""
    figures = []
    for parameter in FOCUS:
        if parameter in df.index and df.loc[parameter].notna().any():
            figures.append((parameter, gw_bar(df, parameter, labels, reference)))
    pair = [p for p in ("Total Hardness", "Total Alkalinity") if p in df.index and df.loc[p].notna().any()]
    if len(pair) == 2:
        figures.append(("Hardness and alkalinity", gw_grouped(df, pair, labels)))
    heat = gw_heatmap(df, labels)
    if heat is not None:
        figures.append(("Relative values across samples", heat))
    return [
        (title, fig.to_html(full_html=False, include_plotlyjs="cdn" if i == 0 else False))
        for i, (title, fig) in enumerate(figures)
    ]


# ------------------------------- SIDEBAR ----------------------------
st.sidebar.markdown("## 💧 EcoNano AI")
st.sidebar.caption("NANOTECHNOLOGY • WATER INNOVATION")
page = st.sidebar.radio(
    "EXPLORE THE PLATFORM",
    [
        "Home", "Groundwater Data", "Groundwater Analysis", "Remediation Research", "Assessment Report",
        "Water Analyzer", "What-if Simulator", "Material Explorer",
        "AI Comparison", "Sustainability", "Research Library", "Nano Quiz", "About & Limitations",
    ],
)
st.sidebar.divider()
st.sidebar.markdown("**Prototype status**")
st.sidebar.markdown('<span class="status-pill">● Computational demo</span>', unsafe_allow_html=True)
st.sidebar.caption("Scenario pages use illustrative scores. The groundwater pages use laboratory results you provide.")
st.sidebar.markdown("---")
st.sidebar.caption("Built around green chemistry, nanomaterials and responsible innovation.")

# -------------------------------- HOME ------------------------------
if page == "Home":
    st.markdown("""
    <div class="hero-animated">
      <span class="drop" style="right:8%;top:14%">💧</span>
      <span class="drop" style="right:20%;top:52%;animation-delay:1.2s">💧</span>
      <span class="drop" style="right:3%;top:62%;animation-delay:2.1s">🧪</span>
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
    cols = st.columns(4)
    groundwater_cards = [
        ("🗂️", "Groundwater Data", "Upload or enter laboratory results and name your sampling locations."),
        ("📊", "Groundwater Analysis", "Screen values, find gaps and compare parameters across samples."),
        ("🧲", "Remediation Research", "See what ZnO, TiO₂ and Fe₃O₄ are studied for and what limits them."),
        ("📄", "Assessment Report", "Download a report with statistics, charts, gaps and observations."),
    ]
    for col, (icon, title, desc) in zip(cols, groundwater_cards):
        with col:
            st.markdown(
                f'<div class="feature-card"><div style="font-size:1.8rem">{icon}</div>'
                f'<h3>{title}</h3><p>{desc}</p></div>',
                unsafe_allow_html=True,
            )
    st.write("")
    glance_df, glance_labels, _ = gw_ensure()
    st.markdown('<div class="section-kicker">YOUR GROUNDWATER DATA AT A GLANCE</div>', unsafe_allow_html=True)
    glance = [
        (glance_df.shape[1], "Samples", "#087F75"),
        (glance_df.shape[0], "Parameters", "#247BA0"),
        (f"{int(glance_df.notna().sum().sum())}/{glance_df.size}", "Values reported", "#7256A8"),
    ]
    if "Total Hardness" in glance_df.index and glance_df.loc["Total Hardness"].notna().any():
        top_sample = glance_df.loc["Total Hardness"].idxmax()
        glance.append((f"{glance_df.at['Total Hardness', top_sample]:g}",
                       f"Highest hardness, {label_text(top_sample, glance_labels)}", "#A21CAF"))
    for col, (number, caption, accent) in zip(st.columns(len(glance)), glance):
        col.markdown(
            f'<div class="stat-card" style="--accent:{accent}"><div class="num">{number}</div>'
            f'<div class="lbl">{caption}</div></div>',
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
            color_discrete_sequence=["#087F75", "#247BA0", "#7256A8", "#E11D48"],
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
        color_discrete_sequence=["#087F75", "#247BA0", "#7256A8", "#E11D48"],
    )
    fig.update_traces(textposition="outside")
    fig.update_layout(yaxis_range=[0, 108])
    st.plotly_chart(plot_layout(fig), use_container_width=True)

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

# --------------------------- GROUNDWATER DATA -----------------------
elif page == "Groundwater Data":
    df, labels, reference = gw_ensure()
    st.markdown('<div class="section-kicker">LABORATORY RESULTS</div>', unsafe_allow_html=True)
    st.title("🗂️ Groundwater Data")
    notice = st.session_state.pop("gw_notice", None)
    if notice:
        st.warning(notice)
    st.write(
        "Load laboratory results for your own samples. The other groundwater pages read whatever is stored here. "
        "The page starts with the five Sargodha samples from the project notebook."
    )
    tab_upload, tab_edit, tab_names = st.tabs(["Upload a file", "Edit or add values", "Sample names"])

    with tab_upload:
        st.write(
            "Use one row per parameter and one column per sample, with the parameter names in the first column. "
            "This is the layout of the Excel file exported from the Colab notebook."
        )
        layout = st.radio("File layout", ["Parameters in rows", "Samples in rows"], horizontal=True, key="gw_layout")
        uploaded = st.file_uploader("Laboratory results (.csv or .xlsx)", type=["csv", "xlsx"], key="gw_upload")
        if uploaded is not None:
            try:
                new_table, n_skipped = read_results(uploaded, samples_in_rows=(layout == "Samples in rows"))
            except Exception as error:
                st.error(f"The file could not be read: {error}")
            else:
                st.dataframe(new_table, use_container_width=True)
                if n_skipped:
                    st.warning(
                        f"{n_skipped} cell(s) were not plain numbers (for example '<0.05' or 'ND') and were treated as missing."
                    )
                if st.button("Use this data", key="gw_use_upload"):
                    st.session_state["gw_labels"] = {}
                    gw_set(new_table)
                    st.rerun()
        if st.button("Restore the five Sargodha samples", key="gw_restore"):
            st.session_state["gw_labels"] = dict(DEFAULT_LABELS)
            gw_set(load_default())
            st.rerun()

    with tab_edit:
        st.write(
            "Change a value, or add a row at the bottom for another parameter. Leave a cell empty when a parameter "
            "was not measured. Select Apply changes so the other pages use the edited table."
        )
        edited = committed_editor(
            "gw_data", df.reset_index(), "Apply changes",
            hide_index=True, num_rows="dynamic", use_container_width=True,
        )
        if edited is not None:
            names = edited["Parameter"].dropna().map(normalise_name)
            repeated = sorted(set(names[names.duplicated()]))
            cleaned, _ = clean_table(edited.set_index("Parameter"))
            if repeated:
                st.session_state["gw_notice"] = (
                    f"{', '.join(repeated)} appeared more than once. Only the first row for each was kept. "
                    "Edit the existing row instead of adding a second one."
                )
            gw_set(cleaned)
            st.rerun()
        add_left, add_right = st.columns([3, 1])
        new_name = add_left.text_input(
            "Add a sample column", placeholder="Sample 6", key=f"gw_new_{st.session_state.get('gw_data_ver', 0)}"
        )
        if add_right.button("Add column", key="gw_add_column"):
            name = new_name.strip()
            if not name:
                st.warning("Enter a name for the new sample first.")
            elif name in df.columns:
                st.warning("A sample with that name already exists.")
            else:
                grown = df.copy()
                grown[name] = np.nan
                gw_set(grown)
                st.rerun()

    with tab_names:
        st.write("Describe where each sample came from. These names appear on charts and in the report.")
        version = st.session_state.get("gw_data_ver", 0)
        name_cols = st.columns(2)
        for i, sample in enumerate(df.columns):
            labels[sample] = name_cols[i % 2].text_input(
                sample, value=labels.get(sample, sample), key=f"gw_label_{version}_{sample}"
            )

    st.divider()
    m1, m2, m3 = st.columns(3)
    m1.metric("Samples", df.shape[1])
    m2.metric("Parameters", df.shape[0])
    m3.metric("Values reported", f"{int(df.notna().sum().sum())} of {df.size}")
    st.subheader("Current data")
    shown = df.copy()
    shown.insert(0, "Unit", [unit_for(p) for p in shown.index])
    shown.columns = ["Unit"] + [label_text(c, labels) for c in df.columns]
    st.dataframe(shown, use_container_width=True)

# -------------------------- GROUNDWATER ANALYSIS --------------------
elif page == "Groundwater Analysis":
    df, labels, reference = gw_ensure()
    st.markdown('<div class="section-kicker">MEASURED DATA</div>', unsafe_allow_html=True)
    st.title("📊 Groundwater Analysis")
    if df.empty:
        st.info("There is no data yet. Add results on the Groundwater Data page.")
        st.stop()
    chosen = st.multiselect(
        "Samples to compare", list(df.columns), default=list(df.columns),
        format_func=lambda s: label_text(s, labels),
    )
    if not chosen:
        st.info("Select at least one sample to continue.")
        st.stop()
    sub = df[chosen]
    measured = [p for p in sub.index if sub.loc[p].notna().any()]
    findings = screen(sub, reference, labels)
    flagged = sorted(set(findings.loc[findings["Finding"] == "Check the entry", "Parameter"]))
    tab_cards, tab_screen, tab_param, tab_over, tab_rel = st.tabs(
        ["Sample profiles", "Data screening", "Parameter explorer", "Overview", "Relationships"]
    )

    with tab_cards:
        st.write(
            "One card per sample. Hardness classes use the common USGS bands for mg/L as CaCO3. "
            "The water type is the major cation with the largest equivalent concentration among those reported."
        )
        card_cols = st.columns(3)
        for i, sample in enumerate(sub.columns):
            profile = sample_profile(sub, sample, labels)
            chips = []
            if profile["hardness_class"]:
                chips.append(f"{profile['hardness_class']} water ({profile['hardness']:g})")
            if profile["type"]:
                chips.append(profile["type"])
            if profile["alkalinity"] is not None:
                chips.append(f"Alkalinity {profile['alkalinity']:g}")
            chips.append(f"{profile['reported']} of {profile['total']} parameters")
            chip_html = "".join(f'<span class="chip">{chip}</span>' for chip in chips)
            card_cols[i % 3].markdown(
                f'<div class="sample-card" style="--accent:{profile["colour"]}">'
                f'<div class="top">💧 {profile["title"]}</div><div class="body">{chip_html}</div></div>',
                unsafe_allow_html=True,
            )

    with tab_screen:
        st.write(
            "This is a rule-based check of the reported values. It compares them with the reference values below, "
            "points out entries worth confirming and lists missing measurements. It is not a machine-learning model, and it does not decide whether the water is safe to drink."
        )
        with st.expander("Reference values used for screening"):
            st.caption(
                "Edit these to match the standard you work to, for example the current WHO guidelines or Pakistan NSDWQ. "
                "Check them against the published standard before relying on them. Leave a limit empty to skip it."
            )
            new_ref = committed_editor(
                "gw_ref", reference, "Apply reference values",
                hide_index=True, num_rows="dynamic", use_container_width=True,
            )
            if new_ref is not None:
                st.session_state["gw_reference"] = new_ref.reset_index(drop=True)
                st.rerun()
        counts = sub.notna().sum(axis=1)
        s1, s2, s3 = st.columns(3)
        s1.metric("Parameters in every selected sample", f"{int((counts == sub.shape[1]).sum())} of {len(sub)}")
        s2.metric(
            "Values above or below a reference value",
            int(findings["Finding"].isin(["Above reference value", "Below reference value"]).sum()),
        )
        s3.metric("Entries to double-check", int((findings["Finding"] == "Check the entry").sum()))

        st.subheader("Reported values outside the reference values")
        if findings.empty:
            st.info("No reported value falls outside the reference values in the table above.")
        else:
            st.dataframe(findings, use_container_width=True, hide_index=True)

        st.subheader("Measurement coverage")
        st.dataframe(coverage_table(sub, labels), use_container_width=True)

        st.subheader("Data gaps")
        gaps = data_gaps(sub, labels)
        gap_lines = [
            f"- **{', '.join(params)}** missing for: {', '.join(samples)}" for params, samples in gaps["partial"]
        ]
        if gaps["absent"]:
            gap_lines.append(f"- Not in the data at all: {', '.join(gaps['absent'])}")
        gap_lines.append(
            "- Usually part of a standards-based drinking-water check but not covered by this app: "
            + ", ".join(gaps["extra"])
        )
        st.markdown("\n".join(gap_lines))

        wide = spread(sub, labels)
        if not wide.empty:
            st.subheader("Large differences between samples")
            st.caption("The highest value is at least ten times the lowest. This may be real variation or a data-entry problem.")
            st.dataframe(wide, use_container_width=True, hide_index=True)

        st.subheader("Ionic balance check")
        st.caption(
            "A standard quality check on a major-ion analysis. It needs calcium, magnesium, sodium, potassium, alkalinity, "
            "sulphate, chloride and nitrate for the same sample. Alkalinity is treated as bicarbonate and nitrate as NO3. "
            "A common acceptance limit is plus or minus 5 percent."
        )
        st.dataframe(ionic_balance(sub, labels), use_container_width=True, hide_index=True)

        st.subheader("Preliminary observations")
        for note in observations(sub, labels, reference):
            st.markdown(f"- {note}")

    with tab_param:
        if not measured:
            st.info("The selected samples have no values.")
        else:
            ordered = [p for p in FOCUS if p in measured] + [p for p in measured if p not in FOCUS]
            parameter = st.selectbox(
                "Parameter", ordered,
                format_func=lambda p: f"{p} ({unit_for(p)})" if unit_for(p) else p,
            )
            values = sub.loc[parameter].dropna()
            unit = unit_for(parameter)
            p1, p2, p3 = st.columns(3)
            p1.metric(f"Highest ({label_text(values.idxmax(), labels)})", f"{values.max():g}")
            p2.metric(f"Lowest ({label_text(values.idxmin(), labels)})", f"{values.min():g}")
            p3.metric("Samples with a value", f"{len(values)} of {sub.shape[1]}")
            st.plotly_chart(gw_bar(sub, parameter, labels, reference), use_container_width=True)
            not_measured = [label_text(s, labels) for s in sub.columns if pd.isna(sub.at[parameter, s])]
            if not_measured:
                st.caption("Not measured in: " + ", ".join(not_measured))
            note = reference_text(parameter, reference)
            if note:
                st.caption(note)
            if parameter in ("Nitrate", "Nitrite"):
                st.caption(
                    "Laboratories report nitrate as NO3 or as nitrogen (NO3-N), and nitrite as NO2 or as nitrogen (NO2-N). "
                    "Check which form your values use before comparing them with a reference value."
                )
            if parameter in flagged:
                st.warning(
                    f"One or more {parameter} values are more than ten times the reference value. "
                    "Confirm the unit, dilution factor and transcription with the laboratory before interpreting this chart."
                )

    with tab_over:
        heat = gw_heatmap(sub, labels)
        if heat is None:
            st.info("At least one parameter needs values in two or more of the selected samples.")
        else:
            st.plotly_chart(heat, use_container_width=True)
            st.caption(
                "Each row is scaled from 0 (lowest selected sample) to 1 (highest) so parameters with different units can share "
                "one chart. The colour shows rank within a row. It does not show how high the concentration is."
            )
        radar = gw_radar(sub, labels)
        if radar is not None:
            st.subheader("Major-ion profile")
            st.plotly_chart(radar, use_container_width=True)
        st.subheader("Compare parameters side by side")
        options = [p for p in measured if sub.loc[p].notna().sum() >= 2]
        picked = st.multiselect(
            "Parameters", options, default=[p for p in ("Total Hardness", "Total Alkalinity") if p in options],
        )
        if picked:
            st.plotly_chart(gw_grouped(sub, picked, labels), use_container_width=True)
            st.caption("Parameters with very different ranges are easier to read one at a time on the Parameter explorer tab.")

    with tab_rel:
        corr_fig = gw_corr(sub)
        if corr_fig is None:
            st.info("Correlation needs at least three samples and two parameters with three or more values each.")
        else:
            st.plotly_chart(corr_fig, use_container_width=True)
            st.warning(
                "With three to five samples a correlation coefficient can be large by chance. Treat these as hints for further "
                "sampling and not as evidence of a relationship."
            )
            if flagged:
                st.warning(
                    f"{', '.join(flagged)} contain entries flagged on the screening tab, and those values strongly affect "
                    "every coefficient that involves them."
                )

# -------------------------- REMEDIATION RESEARCH --------------------
elif page == "Remediation Research":
    df, labels, reference = gw_ensure()
    st.markdown('<div class="section-kicker">NANOMATERIAL RESEARCH OPTIONS</div>', unsafe_allow_html=True)
    st.title("🧲 Sustainable Nanomaterial Options")
    st.write(
        "This page connects the measured groundwater chemistry to three nanomaterials. It explains what each material is "
        "studied for and what could limit it. It does not predict that any material will remove a contaminant from these samples."
    )
    st.subheader("Water chemistry that matters for treatment experiments")
    st.dataframe(matrix_table(df, labels), use_container_width=True)
    st.caption(
        "Alkalinity, chloride, sulphate, nitrate and hardness ions make up the water matrix. They can change how a "
        "nanomaterial behaves compared with a test in pure water."
    )
    material_names = ["ZnO", "TiO₂", "Fe₃O₄"]
    for tab, name in zip(st.tabs(material_names), material_names):
        with tab:
            notes = MATERIAL_NOTES[name]
            detail = MATERIALS[name]
            st.markdown(f"### {detail['icon']} {name} nanoparticles")
            st.markdown(
                f'<div class="info-card"><b>Potential research application</b><br>{notes["application"]}</div>',
                unsafe_allow_html=True,
            )
            st.write("")
            st.markdown(f"**How it may work.** {detail['mechanism']}")
            st.markdown("**Limitations to plan for**")
            for line in notes["limits"] + [detail["caution"]]:
                st.markdown(f"- {line}")
            context = material_context(name, df, labels)
            if context:
                st.markdown("**In the context of your samples**")
                for line in context:
                    st.markdown(f"- {line}")
    st.subheader("Possible research directions")
    for item in research_directions(df, labels):
        st.markdown(f"- {item}")

# ---------------------------- ASSESSMENT REPORT ---------------------
elif page == "Assessment Report":
    df, labels, reference = gw_ensure()
    st.markdown('<div class="section-kicker">REPORT</div>', unsafe_allow_html=True)
    st.title("📄 Groundwater Assessment Report")
    st.write(
        "The report collects the sample comparison, summary statistics, charts, data gaps, preliminary observations and "
        "remediation research directions for the data stored on the Groundwater Data page."
    )
    if df.empty:
        st.info("There is no data yet. Add results on the Groundwater Data page.")
        st.stop()
    if st.button("Generate Groundwater Assessment Report", use_container_width=True):
        with st.spinner("Building the report"):
            st.session_state["gw_report"] = build_report(df, labels, reference, gw_report_figures(df, labels, reference))
            st.session_state["gw_report_time"] = datetime.now()
    if "gw_report" in st.session_state:
        st.success(f"The report was generated on {st.session_state['gw_report_time']:%d %b %Y at %H:%M}.")
        st.download_button(
            "⬇️ Download groundwater assessment report (HTML)",
            st.session_state["gw_report"],
            "econano_groundwater_report.html",
            "text/html",
            use_container_width=True,
        )
        st.caption(
            "The report reflects the data at the time it was generated, so generate it again after changing values. "
            "The charts load from the internet when the file is opened. Use your browser's print option to save it as a PDF."
        )
    else:
        st.info("Select the button above to build the report.")

# ------------------------------- NANO QUIZ --------------------------
elif page == "Nano Quiz":
    st.markdown('<div class="section-kicker">TEST YOUR KNOWLEDGE</div>', unsafe_allow_html=True)
    st.title("🎯 Nano Water Quiz")
    st.write("Five quick questions based on what this website covers. Pick an answer for each one, then check your score.")
    quiz = [
        ("Which material on this site is described as a magnetic adsorbent?",
         ["ZnO", "TiO₂", "Fe₃O₄", "Biochar composite"], "Fe₃O₄",
         "Fe₃O₄ can be pulled out of water with a magnet, which is why it is studied for separation."),
        ("Which pair is mainly studied for light-driven (photocatalytic) breakdown of organic pollutants?",
         ["ZnO and TiO₂", "Fe₃O₄ and biochar", "Only biochar", "Neither"], "ZnO and TiO₂",
         "Both are photocatalysts. Many TiO₂ forms need UV light unless they are modified."),
        ("Why can high alkalinity matter in a photocatalysis experiment?",
         ["It makes the water acidic", "Bicarbonate can react with the radicals that drive the reaction",
          "It turns nanoparticles into metal", "It never matters"],
         "Bicarbonate can react with the radicals that drive the reaction",
         "Water chemistry can slow the reaction, so tests in pure water may not carry over to groundwater."),
        ("What does an ionic balance check show?",
         ["Whether the water is safe to drink", "Whether positive and negative charge from the measured ions roughly match",
          "The age of the groundwater", "The bacteria count"],
         "Whether positive and negative charge from the measured ions roughly match",
         "It is a quality check on a lab analysis. A large imbalance points to a missing ion or an error."),
        ("Does a green synthesis route automatically make a nanomaterial safe?",
         ["Yes, always", "No, safety needs evidence across the whole life cycle", "Only for metal oxides", "Only below 100 nm"],
         "No, safety needs evidence across the whole life cycle",
         "Residues, leaching and end-of-life handling still need to be checked."),
    ]
    answers = []
    for i, (question, options, _, _) in enumerate(quiz):
        answers.append(st.radio(f"{i + 1}. {question}", options, index=None, key=f"quiz_{i}"))
    if st.button("Check my answers", use_container_width=True):
        score_total = sum(1 for given, item in zip(answers, quiz) if given == item[2])
        st.markdown(
            f'<div class="stat-card" style="--accent:#087F75"><div class="num">{score_total} / {len(quiz)}</div>'
            f'<div class="lbl">Your score</div></div>',
            unsafe_allow_html=True,
        )
        for i, (given, item) in enumerate(zip(answers, quiz)):
            mark = "✅" if given == item[2] else "❌"
            st.markdown(f"{mark} **Question {i + 1}.** Answer: {item[2]}. {item[3]}")
        if score_total >= 4:
            st.balloons()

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
        "- Accepts uploaded or typed groundwater laboratory results and compares samples\n"
        "- Screens reported values against editable reference values and lists missing measurements\n"
        "- Describes how three nanomaterials relate to the measured water chemistry\n"
        "- Provides material mechanisms and sustainability discussion prompts\n"
        "- Shows sample profile cards, a major-ion radar chart and a short quiz\n"
        "- Generates downloadable HTML scenario and groundwater assessment reports"
    )
    st.subheader("What it does not do")
    st.markdown(
        "- Does not connect to a sensor or run laboratory analysis; groundwater results are entered or uploaded by the user\n"
        "- Does not use a trained model for the groundwater screening, which is rule based\n"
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
