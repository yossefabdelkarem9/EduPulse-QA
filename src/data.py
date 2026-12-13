"""Reads config.yaml and the CSV files. This is the ONLY place that touches files,
so switching from synthetic to real data is just a change of `data_dir` in config.yaml."""
from pathlib import Path

import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parent.parent
CONFIG = yaml.safe_load((ROOT / "config.yaml").read_text(encoding="utf-8"))
DATA_DIR = ROOT / CONFIG["data_dir"]
BYLAW_DIR = ROOT / CONFIG["bylaw_dir"]


def term_index(year: str, term: str) -> int:
    """Sortable number for a term: '2024/2025' FALL -> 4048, SPRING -> 4049."""
    return int(str(year)[:4]) * 2 + (0 if term == "FALL" else 1)


# ── bylaw catalog ──
def courses() -> pd.DataFrame:            # code, name_en, name_ar, hours, level, term
    return pd.read_csv(BYLAW_DIR / "courses.csv")


def plan() -> pd.DataFrame:               # major, code, category, type (R = mandatory, E = elective)
    return pd.read_csv(BYLAW_DIR / "plan.csv")


def prerequisites() -> pd.DataFrame:      # code, prereq
    return pd.read_csv(BYLAW_DIR / "prerequisites.csv")


# ── student data (synthetic or real) ──
def students() -> pd.DataFrame:           # student_id, intake_year, major, status
    return pd.read_csv(DATA_DIR / "students.csv")


def enrollments() -> pd.DataFrame:
    """student_id, code, academic_year, term, mark, letter, points (+ hours, term_index)."""
    enr = pd.read_csv(DATA_DIR / "enrollments.csv")
    enr = enr.merge(courses()[["code", "hours"]], on="code", how="left")
    enr["term_index"] = [term_index(y, t) for y, t in zip(enr.academic_year, enr.term)]
    return enr


def surveys() -> pd.DataFrame:            # code, academic_year, term, q1..q5 (1-5), comment
    return pd.read_csv(DATA_DIR / "surveys.csv")


def documents() -> pd.DataFrame:          # doc_id, title, doc_type, code, academic_year, text
    return pd.read_csv(DATA_DIR / "documents.csv").fillna("")


def save_documents(docs: pd.DataFrame) -> None:
    docs.to_csv(DATA_DIR / "documents.csv", index=False)


def data_exists() -> bool:
    return all((DATA_DIR / f).exists() for f in
               ["students.csv", "enrollments.csv", "surveys.csv", "documents.csv"])
