"""Import the college bylaw workbook (كلية.xlsx) into clean CSV files.

Outputs (in the data folder):
    study_plan.csv     term, level, course_code   (courses scheduled for each level, from timetables)
    courses.csv        course_code, name_ar, name_en, credit_hours, dept, level, term_offered
    requirements.csv   major, course_code, category, req_type (R = mandatory, E = elective)
    prerequisites.csv  major, course_code, prereq_code   (major = ALL for common rules)
    import_report.txt  every correction / anomaly found while parsing

The workbook is built for printing, not for machines: course codes are written in many
ways (`CS 141`, `CS141  `, ` CE 221`), a course with several prerequisites continues on
extra rows, and a few codes conflict. Each fix below is logged in the report.

Usage:  python -m src.import_bylaw
"""
from __future__ import annotations

import re
from pathlib import Path

import openpyxl
import pandas as pd

from src.config import ROOT, data_dir, get_config
from src.course_names import ENGLISH_NAMES

CODE_RE = re.compile(r"^[A-Z]{2,4}\d{3}$")
MAJORS = ["CS", "IS", "IT", "MM"]
SHEET_MAJOR = {"علوم": "CS", "نظم": "IS", "تكنولوجيا": "IT", "وسائط": "MM", "مستوى اول": "ALL"}
TERM_MAP = {"الاول": "FALL", "الثانى": "SPRING"}

# Known typos in the workbook: (wrong code) -> right code
CODE_FIXES = {"CS652": "CS352"}

# ───────────── timetables: which term each course is actually offered in (R-17) ─────────────
_DIAC = re.compile(r"[\u0617-\u061A\u064B-\u0652\u0640]")
# spelling variants between the bylaw sheet and the timetables
TOKEN_ALIASES = {"رياضيات": "رياضه", "انجيلزيه": "انجليزيه", "استراتجيه": "استراتيجيه",
                 "رؤيا": "رؤيه"}


def name_tokens(text) -> set:
    """Normalized word set of an Arabic course name (order-free, prefix-free)."""
    t = _DIAC.sub("", str(text))
    t = re.sub("[إأآ]", "ا", t).replace("ة", "ه").replace("ى", "ي")
    t = re.sub(r"(\d+)", r" \1 ", t)
    t = re.sub(r"[^\w\s]", " ", t)
    out = set()
    for w in t.split():
        prev = None
        while prev != w:
            prev = w
            for p in ("وال", "بال", "لل", "ال"):
                if w.startswith(p) and len(w) - len(p) >= 3:
                    w = w[len(p):]
                    break
            else:
                if w.startswith("و") and len(w) > 4:
                    w = w[1:]
        out.add(TOKEN_ALIASES.get(w, w))
    return out


SHEET_LEVEL = {"الاولى": 1, "الأولى": 1, "الثانية": 2, "الثالثة": 3, "الرابعة": 4}


def timetable_terms(course_names: dict, files: dict, log: set) -> tuple[dict, set]:
    """From the official student timetables return
    - course_code -> {'FALL', 'SPRING'}  (the terms the course is offered in), and
    - {(term, level, course_code)}       (the courses scheduled for each level = study plan).

    A cell matches a course when all words of the course name appear in the cell
    (instructor names, rooms and word order are ignored); the longest name wins.
    Only the regular-program sheets ('الفرقة ...') are used — special programs and
    graduation-exception sheets are skipped."""
    catalog = [(code, name_tokens(name)) for code, name in course_names.items()]
    found: dict = {}
    plan: set = set()
    for term, path in files.items():
        path = ROOT / path
        if not path.exists():
            log.add(f"Timetable not found for {term}: {path.name}")
            continue
        wb = openpyxl.load_workbook(path, data_only=True)
        for ws in wb:
            if not ws.title.strip().startswith("الفرقة"):
                continue
            level = next((v for k, v in SHEET_LEVEL.items() if k in ws.title), None)
            for row in ws.iter_rows(values_only=True):
                for cell in row:
                    if not isinstance(cell, str) or len(cell.strip()) < 4:
                        continue
                    tokens = name_tokens(cell)
                    best = max(((c, t) for c, t in catalog if t and t <= tokens),
                               key=lambda ct: len(ct[1]), default=None)
                    if best:
                        found.setdefault(best[0], set()).add(term)
                        if level:
                            plan.add((term, level, best[0]))
    return found, plan


def norm_code(value) -> str | None:
    if value is None:
        return None
    code = re.sub(r"\s+", "", str(value)).upper()
    code = CODE_FIXES.get(code, code)
    return code if CODE_RE.match(code) else None


def norm_text(value) -> str:
    return re.sub(r"\s+", " ", str(value)).strip() if value is not None else ""


def correct_code(code: str, name: str, log: set) -> str:
    """Resolve the IS project/training code conflicts (see report)."""
    if "مشروع نظم معلومات" in name:
        new = "IS452" if name.endswith("1") else "IS453"
    elif "تدريب ميدانى نظم" in name:
        new = "IS352"
    else:
        return code
    if new != code:
        log.add(f"Code conflict: '{code}' named '{name}' -> {new} (IS451 is the 'Social IS' elective)")
    return new


def parse_term(value) -> str | None:
    text = norm_text(value)
    terms = {v for k, v in TERM_MAP.items() if k in text}
    if len(terms) == 2:
        return "BOTH"
    return terms.pop() if terms else None


def req_type(value) -> str | None:
    text = norm_text(value)
    if "اجبار" in text:
        return "R"
    if "اختيار" in text:
        return "E"
    return None


def sheet_major(sheet_name: str) -> str | None:
    for key, major in SHEET_MAJOR.items():
        if key in sheet_name:
            return major
    return None


def category_of(sheet_name: str, title: str) -> str:
    if "انسانية" in sheet_name:
        return "HUM"
    if "مشروعات" in sheet_name:
        return "PROJECT"
    if "اساسية" in sheet_name:
        return "CORE" if "الحوسبة" in title else "BASIC_SCI"
    return "SPEC"


def parse_workbook(path: Path):
    wb = openpyxl.load_workbook(path, data_only=True)
    courses: dict[str, dict] = {}
    requirements: list[dict] = []
    prereqs: list[dict] = []
    log: set[str] = set()

    def add_course(code, name, hours, term):
        info = courses.setdefault(code, {"name_ar": name, "credit_hours": hours, "term": None})
        if info["credit_hours"] != hours:
            log.add(f"Credit-hour conflict for {code}: {info['credit_hours']} vs {hours} (kept first)")
        if term and not info["term"]:
            info["term"] = term

    for sheet_name in wb.sheetnames:
        if "التقييم" in sheet_name:
            continue  # grade table lives in config.yaml
        ws = wb[sheet_name]
        cols, block, title, spec_mode, last_code = {}, None, "", None, None

        for row in ws.iter_rows():
            cells = {c.column: c.value for c in row if c.value is not None and norm_text(c.value)}
            if not cells:
                continue
            texts = {col: norm_text(v) for col, v in cells.items()}

            # Header row -> start a new block
            if any(t == "كود المادة" for t in texts.values()):
                cols = {}
                for col, text in texts.items():
                    for label in ("كود المادة", "اسم المادة", "عدد ساعات", "الترم", "متطلب المادة",
                                  *MAJORS):
                        if text == label:
                            cols[label] = col
                if "متطلب المادة" in cols:
                    block = "LEVEL"
                elif all(m in cols for m in MAJORS):
                    block = "CATEGORY"
                else:
                    block = "SPEC"
                spec_mode, last_code = None, None
                continue

            if block is None or "كود المادة" not in cols:
                title = " ".join(texts.values())
                continue

            row_text = " ".join(texts.values())
            if "اجمالى" in row_text:
                if block == "SPEC" and "اجبارى" in row_text:
                    spec_mode = "E"  # mandatory part finished, electives follow
                continue
            if "مقررات" in row_text and norm_code(cells.get(cols["كود المادة"])) is None:
                title, block = row_text, None  # a new titled section
                continue

            code = norm_code(cells.get(cols["كود المادة"]))
            hours = cells.get(cols.get("عدد ساعات"))
            name = texts.get(cols.get("اسم المادة"), "")
            major = sheet_major(sheet_name)

            if code and isinstance(hours, (int, float)):
                code = correct_code(code, name, log)
                term = parse_term(cells.get(cols.get("الترم")))
                add_course(code, name, int(hours), term)
                last_code = code

                if block == "CATEGORY":
                    major_cols = {cols[m] for m in MAJORS}
                    for m in MAJORS:
                        c = cols[m]
                        value = cells.get(c) or (cells.get(c + 1) if c + 1 not in major_cols else None)
                        rtype = req_type(value)
                        if rtype:
                            requirements.append({"major": m, "course_code": code,
                                                 "category": category_of(sheet_name, title),
                                                 "req_type": rtype})
                elif block == "SPEC":
                    c = cols["CS"]  # the column is labelled 'CS' in every specialization sheet
                    rtype = req_type(cells.get(c) or cells.get(c + 1))
                    if rtype:
                        spec_mode = rtype
                    requirements.append({"major": major, "course_code": code,
                                         "category": "SPEC", "req_type": spec_mode or "R"})

            if block == "LEVEL" and last_code:
                # prerequisite on this row (course row or continuation row)
                for col in sorted(cells):
                    if col < cols["متطلب المادة"]:
                        continue
                    pre = norm_code(cells[col])
                    if pre:
                        prereqs.append({"major": major, "course_code": last_code, "prereq_code": pre})
                        break

    return courses, requirements, prereqs, log


def build_tables(path: Path):
    courses, requirements, prereqs, log = parse_workbook(path)
    cfg = get_config()["bylaw"]
    tt, plan = timetable_terms({c: i["name_ar"] for c, i in courses.items()},
                               get_config()["data"].get("timetables", {}), log)
    pinned = set(get_config()["data"].get("offered_both_terms", []))

    def offered(code, sheet_term):
        if code in pinned:
            return "BOTH", "college decision"
        terms = tt.get(code)
        if terms:
            return ("BOTH" if len(terms) == 2 else next(iter(terms))), "timetable"
        return (sheet_term or "BOTH"), ("bylaw sheet" if sheet_term else "unknown")

    course_df = pd.DataFrame([
        {"course_code": code, "name_ar": info["name_ar"],
         "name_en": ENGLISH_NAMES.get(code, info["name_ar"]),
         "credit_hours": info["credit_hours"],
         "dept": re.match(r"[A-Z]+", code).group(), "level": int(re.search(r"\d", code).group()),
         "term_offered": offered(code, info["term"])[0],
         "term_source": offered(code, info["term"])[1]}
        for code, info in sorted(courses.items())
    ])
    for r in course_df.itertuples():
        sheet = courses[r.course_code]["term"]
        if r.term_source == "timetable" and sheet and sheet != r.term_offered:
            log.add(f"Term from timetable differs from bylaw sheet for {r.course_code}: "
                    f"{r.term_offered} (sheet said {sheet})")
    for code in course_df.course_code:
        if code not in ENGLISH_NAMES:
            log.add(f"No English name for {code}")

    req_df = pd.DataFrame(requirements)
    dup = req_df.duplicated(["major", "course_code"], keep="first")
    for _, r in req_df[dup].iterrows():
        log.add(f"Duplicate requirement {r.major}/{r.course_code} in {r.category} (kept first)")
    req_df = req_df[~dup].reset_index(drop=True)

    pre_df = pd.DataFrame(prereqs).drop_duplicates()
    pre_df = pre_df[pre_df.course_code != pre_df.prereq_code]
    unknown = ~pre_df.prereq_code.isin(course_df.course_code)
    for _, r in pre_df[unknown].iterrows():
        log.add(f"Unknown prerequisite {r.prereq_code} for {r.course_code} (dropped)")
    pre_df = pre_df[~unknown].sort_values(["major", "course_code", "prereq_code"]).reset_index(drop=True)

    # Validate mandatory credit totals against the bylaw
    hours = course_df.set_index("course_code").credit_hours
    checks = []
    for major in MAJORS:
        sub = req_df[req_df.major == major].assign(h=lambda d: d.course_code.map(hours))
        for cat, expected in cfg["mandatory_hours"].items():
            got = int(sub[(sub.category == cat) & (sub.req_type == "R")].h.sum())
            pool = int(sub[(sub.category == cat) & (sub.req_type == "E")].h.sum())
            status = "OK" if got == expected else "MISMATCH"
            checks.append(f"{major} {cat:<9} mandatory {got:>3}/{expected:<3} {status}   elective pool {pool} h")
    plan_df = pd.DataFrame(sorted(plan), columns=["term", "level", "course_code"])
    return course_df, req_df, pre_df, plan_df, sorted(log), checks


def run(out_dir: Path | None = None) -> Path:
    out_dir = out_dir or data_dir()
    out_dir.mkdir(parents=True, exist_ok=True)
    xlsx = ROOT / get_config()["data"]["bylaw_xlsx"]
    course_df, req_df, pre_df, plan_df, log, checks = build_tables(xlsx)
    plan_df.to_csv(out_dir / "study_plan.csv", index=False)
    course_df.to_csv(out_dir / "courses.csv", index=False)
    req_df.to_csv(out_dir / "requirements.csv", index=False)
    pre_df.to_csv(out_dir / "prerequisites.csv", index=False)

    src = course_df.term_source.value_counts().to_dict()
    report = [f"Courses: {len(course_df)} | Requirements: {len(req_df)} | Prerequisites: {len(pre_df)}",
              f"Term offering source: {src}",
              "Offered terms: " + str(course_df.term_offered.value_counts().to_dict()),
              "Study plan from timetables (term, level -> courses): " + str(
                  plan_df.groupby(["term", "level"]).size().to_dict()),
              "", "== Credit-hour validation ==", *checks, "", "== Corrections & anomalies ==", *log]
    (out_dir / "import_report.txt").write_text("\n".join(report), encoding="utf-8")
    print("\n".join(report))
    return out_dir


if __name__ == "__main__":
    run()
