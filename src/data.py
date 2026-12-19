"""Reads config.yaml and the CSV files. This is the ONLY place that touches files,
so switching from synthetic to real data is just a change of `data_dir` in config.yaml.
It also cleans the student records before anyone uses them (see clean_enrollments)."""
from pathlib import Path

import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parent.parent
CONFIG = yaml.safe_load((ROOT / "config.yaml").read_text(encoding="utf-8"))
DATA_DIR = ROOT / CONFIG["data_dir"]
BYLAW_DIR = ROOT / CONFIG["bylaw_dir"]

TERMS = ["FIRST", "SECOND", "SUMMER"]                    # order inside one academic year
TERM_NAMES = {"FIRST": "First term", "SECOND": "Second term", "SUMMER": "Summer"}


def term_index(year: str, term: str) -> int:
    """Sortable number for a term: '2024/2025' FIRST -> 6072, SECOND -> 6073, SUMMER -> 6074."""
    return int(str(year)[:4]) * 3 + TERMS.index(term)


def following_term(year: str, term: str, summer: bool = True) -> tuple[str, str]:
    """The term after (year, term): First -> Second -> Summer -> First of the next year."""
    start = int(str(year)[:4])
    if term == "FIRST":
        return year, "SECOND"
    if term == "SECOND" and summer:
        return year, "SUMMER"
    return f"{start + 1}/{start + 2}", "FIRST"


def registration_term(enr: pd.DataFrame) -> tuple[str, str]:
    """The registration the advisor plans: config next_term, in the year of the latest record
    (the next academic year if the latest records are later in the year than next_term)."""
    latest = enr.loc[enr.term_index.idxmax()]
    year, nxt = latest.academic_year, CONFIG["next_term"]
    if TERMS.index(nxt) <= TERMS.index(latest.term):
        year = following_term(year, "SUMMER")[0]
    return year, nxt


def term_label(year: str, term: str) -> str:
    return f"{TERM_NAMES[term]} {year}"


# ── bylaw catalog ──
def courses() -> pd.DataFrame:            # code, name_en, name_ar, hours, level, term (FIRST/SECOND)
    return pd.read_csv(BYLAW_DIR / "courses.csv")


def plan() -> pd.DataFrame:               # major, code, category, type (R = mandatory, E = elective)
    return pd.read_csv(BYLAW_DIR / "plan.csv")


def prerequisites() -> pd.DataFrame:      # code, prereq
    return pd.read_csv(BYLAW_DIR / "prerequisites.csv")


def normal_path() -> pd.DataFrame:        # major, term (1-8), code — the normal student's path
    return pd.read_csv(BYLAW_DIR / "normal_path.csv")


# ── student data (synthetic or real) ──
def students() -> pd.DataFrame:           # student_id, intake_year, major, status
    return pd.read_csv(DATA_DIR / "students.csv")


def raw_enrollments() -> pd.DataFrame:    # the file exactly as it is on disk
    return pd.read_csv(DATA_DIR / "enrollments.csv")


def enrollments() -> pd.DataFrame:
    """Clean enrollments: student_id, code, academic_year, term, mark, letter, points
    (+ hours, term_index)."""
    enr, _ = clean_enrollments(raw_enrollments())
    enr = enr.merge(courses()[["code", "hours"]], on="code", how="left")
    enr["term_index"] = [term_index(y, t) for y, t in zip(enr.academic_year, enr.term)]
    return enr


def clean_enrollments(raw: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Data cleaning. Real registration exports are never clean, so every problem is
    detected, counted and fixed here. Returns (clean table, report of what was done).

    1. course codes with wrong case / spaces ('cs141 ')      -> strip + upper case
    2. term written in different ways ('first', 'Term 2')    -> FIRST / SECOND / SUMMER
    3. exact duplicate rows (the same grade entered twice)   -> removed
    4. marks outside 0..100 (typing errors)                  -> treated as missing
    5. missing marks                                         -> filled from the letter grade
       (the letter is the official grade; the mark is the lowest mark of that letter)
    6. outliers by IQR are only reported: very low marks are real failures, not errors."""
    enr = raw.copy()
    report = {"rows in file": len(enr)}

    code = enr.code.astype(str).str.strip().str.upper()
    report["course codes fixed"] = int((code != enr.code).sum())
    enr["code"] = code

    term_words = {"FIRST": "FIRST", "FIRST TERM": "FIRST", "TERM 1": "FIRST", "1": "FIRST",
                  "SECOND": "SECOND", "SECOND TERM": "SECOND", "TERM 2": "SECOND", "2": "SECOND",
                  "SUMMER": "SUMMER"}
    term = enr.term.astype(str).str.strip().str.upper().map(term_words)
    report["term names fixed"] = int((term != enr.term).sum())
    enr["term"] = term

    report["duplicate rows removed"] = int(enr.duplicated().sum())
    enr = enr.drop_duplicates()

    mark = pd.to_numeric(enr.mark, errors="coerce")
    invalid = (mark < 0) | (mark > 100)
    report["invalid marks (outside 0-100)"] = int(invalid.sum())
    report["missing marks"] = int(mark.isna().sum())
    mark = mark.mask(invalid)
    lowest_mark = {letter: minimum for minimum, letter, _ in CONFIG["grade_scale"]}
    enr["mark"] = mark.fillna(enr.letter.map(lowest_mark)).astype(int)

    q1, q3 = enr.mark.quantile([0.25, 0.75])
    report["IQR outliers (kept, real low marks)"] = int((enr.mark < q1 - 1.5 * (q3 - q1)).sum())
    report["rows after cleaning"] = len(enr)
    return enr.reset_index(drop=True), report


def surveys() -> pd.DataFrame:            # code, academic_year, term, q1..q5 (1-5), comment
    return pd.read_csv(DATA_DIR / "surveys.csv")


def documents() -> pd.DataFrame:          # doc_id, title, doc_type, code, academic_year, text
    return pd.read_csv(DATA_DIR / "documents.csv").fillna("")


def save_documents(docs: pd.DataFrame) -> None:
    docs.to_csv(DATA_DIR / "documents.csv", index=False)


def data_exists() -> bool:
    return all((DATA_DIR / f).exists() for f in
               ["students.csv", "enrollments.csv", "surveys.csv", "documents.csv"])


# ── data schema (drawn on the first page) ──
KEYS = {"students": ["student_id"], "courses": ["code"], "plan": ["major", "code"],
        "prerequisites": ["code", "prereq"], "enrollments": ["student_id", "code", "academic_year", "term"],
        "surveys": [], "documents": ["doc_id"]}
RELATIONS = [("students", "enrollments", "student_id"), ("courses", "enrollments", "code"),
             ("courses", "plan", "code"), ("courses", "prerequisites", "code"),
             ("courses", "surveys", "code"), ("courses", "documents", "code")]


def schema_dot() -> str:
    """Graphviz ERD built from the real CSV headers, so it always matches the files."""
    files = {t: (BYLAW_DIR if t in ("courses", "plan", "prerequisites") else DATA_DIR) / f"{t}.csv"
             for t in KEYS}
    lines = ['digraph { rankdir=LR; node [shape=plaintext fontname="Helvetica" fontsize=11];']
    for table, path in files.items():
        columns = pd.read_csv(path, nrows=0).columns
        rows = "".join(f'<tr><td align="left">{"🔑 " if c in KEYS[table] else ""}{c}</td></tr>'
                       for c in columns)
        lines.append(f'{table} [label=<<table border="0" cellborder="1" cellspacing="0">'
                     f'<tr><td bgcolor="#4C78A8"><font color="white"><b>{table}.csv</b></font></td></tr>'
                     f'{rows}</table>>];')
    lines += [f'{a} -> {b} [label="{col}" fontsize=9 arrowhead=crow];' for a, b, col in RELATIONS]
    return "\n".join(lines) + "}"
