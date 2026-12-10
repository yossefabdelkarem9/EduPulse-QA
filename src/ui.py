"""Shared Streamlit helpers: cached data/model access, chart styling, small components."""
from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from src import data_loader as dl
from src.config import data_dir, get_config

# Validated categorical order (dataviz reference palette, light mode)
SERIES = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300", "#6250d6", "#e34948"]
SEQUENTIAL = ["#dbe9f9", "#a9cbf2", "#6ea7e8", "#2a78d6", "#1d5aa3", "#123b6b"]
MAJOR_COLORS = {"CS": SERIES[0], "IS": SERIES[1], "IT": SERIES[2], "MM": SERIES[3],
                "Undeclared": "#9a9893"}
INK, MUTED, GRID = "#0b0b0b", "#52514e", "#e7e6e2"


def style(fig: go.Figure, height: int = 360, legend: bool = True) -> go.Figure:
    fig.update_layout(
        template="plotly_white", height=height, margin=dict(l=10, r=10, t=50, b=10),
        font=dict(family="Inter, Segoe UI, sans-serif", size=13, color=INK),
        title_font=dict(size=15), colorway=SERIES, showlegend=legend,
        legend=dict(orientation="h", yanchor="top", y=-0.18, xanchor="left", x=0, title=None),
        hoverlabel=dict(bgcolor="white", font_size=12), bargap=0.25,
    )
    fig.update_xaxes(showgrid=False, linecolor=GRID, tickfont=dict(color=MUTED))
    fig.update_yaxes(gridcolor=GRID, zeroline=False, tickfont=dict(color=MUTED))
    return fig


def show(fig: go.Figure, **kw) -> None:
    st.plotly_chart(style(fig, **kw), width="stretch", config={"displaylogo": False})


def css() -> None:
    st.markdown("""
    <style>
      .block-container {padding-top: 1.6rem; max-width: 1300px;}
      div[data-testid="stMetric"] {background: var(--secondary-background-color);
          border-radius: 10px; padding: 12px 16px;}
      div[data-testid="stMetricLabel"] p {font-size: 0.85rem;}
      .ep-card {border: 1px solid rgba(128,128,128,.25); border-radius: 12px; padding: 18px;
          height: 100%;}
      .ep-card h4 {margin: 0 0 6px 0;}
      .ep-tag {display:inline-block; padding:2px 8px; border-radius:999px; font-size:.75rem;
          background: rgba(42,120,214,.12); color:#2a78d6; margin: 2px 4px 2px 0;}
      .ep-muted {color: #8a8984; font-size: .9rem;}
    </style>""", unsafe_allow_html=True)


def ensure_data() -> None:
    """Generate synthetic data on first run (only for a synthetic data folder)."""
    if dl.data_ready():
        return
    cfg = get_config()["data"]
    if cfg.get("auto_generate") and "synthetic" in str(cfg["dir"]):
        with st.spinner("First run: generating synthetic data from the bylaw (about 20 s)…"):
            from src.generate_data import generate
            generate()
            dl.clear_cache()
            st.cache_data.clear()
            st.cache_resource.clear()
    else:
        st.error(f"No data found in `{data_dir()}`. Add the CSV files or change `data.dir` "
                 "in config.yaml.")
        st.stop()


# ─────────────────────────── cached data & models ───────────────────────────
@st.cache_data(show_spinner=False)
def courses() -> pd.DataFrame:
    return dl.load_courses()


@st.cache_data(show_spinner=False)
def students() -> pd.DataFrame:
    return dl.load_students()


@st.cache_data(show_spinner=False)
def enrollments() -> pd.DataFrame:
    return dl.load_enrollments()


@st.cache_data(show_spinner=False)
def surveys() -> pd.DataFrame:
    return dl.load_surveys()


@st.cache_data(show_spinner="Computing student standings…")
def student_summary() -> pd.DataFrame:
    """Current CGPA, hours, level and probation for every student."""
    bylaw, enr = dl.get_bylaw(), dl.load_enrollments()
    groups = {sid: g.to_dict("records") for sid, g in enr.groupby("student_id")}
    rows = []
    for s in dl.load_students().itertuples():
        st_ = bylaw.state_from_records(s.student_id, s.major, groups.get(s.student_id, []))
        rows.append({"student_id": s.student_id, "intake_year": s.intake_year,
                     "major": s.major if isinstance(s.major, str) else "Undeclared",
                     "status": s.status, "cgpa": st_.cgpa, "passed_hours": st_.passed_hours,
                     "level": st_.level, "on_probation": st_.on_probation and s.status == "ACTIVE"})
    return pd.DataFrame(rows)


@st.cache_resource(show_spinner="Building the archive index…")
def archive(_version: int = 0):
    from src.archive import Archive
    return Archive(dl.load_documents())


@st.cache_resource(show_spinner="Loading the grade-prediction model…")
def predictor():
    from src.predictor import GradePredictor
    return GradePredictor()


@st.cache_resource(show_spinner=False)
def advisor():
    from src.advisor import Advisor
    return Advisor(predictor())


def data_source_badge() -> None:
    folder = get_config()["data"]["dir"]
    kind = "Synthetic demo data" if "synthetic" in folder else "Real anonymized data"
    st.sidebar.caption(f"**Data source:** {kind}  \n`{folder}`")


def course_label(code: str) -> str:
    c = courses().set_index("course_code")
    return f"{code} — {c.name_en[code]}" if code in c.index else code


def bar(df, x, y, title, color=None, orientation="v", height=360, **kw):
    fig = px.bar(df, x=x, y=y, color=color, orientation=orientation, title=title,
                 color_discrete_sequence=SERIES, **kw)
    fig.update_traces(marker_line_width=0)
    return style(fig, height=height, legend=color is not None)
