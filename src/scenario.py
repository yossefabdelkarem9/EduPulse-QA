"""Reference scenario: the "normal" student who never fails and registers exactly 18 hours
every term — 144 hours = 8 terms x 18 hours, 4 years, no summer.

    python -m src.scenario            # prints the plan of every major

The plan is a small integer program (scipy milp). x[course, term] = 1 if taken in that term:
    1. every mandatory course once, every elective at most once
    2. each elective group: exactly its bylaw hours (so the total is exactly 144)
    3. exactly 18 hours in every term
    4. a course only in the term the timetable offers it (First / Second); terms 1-4
       (years 1-2) only general courses; a mandatory course never before its year, an
       elective at most one year early
    5. a prerequisite in an earlier term
Among the plans that fit, each course as close to its own year as possible.
Then the plan is replayed through the bylaw rules engine (rules.eligible_courses):
every course must be eligible in its term. The tests run this check."""
import numpy as np
from scipy.optimize import LinearConstraint, milp

from src import data
from src.data import CONFIG, TERM_NAMES
from src.rules import GENERAL, Catalog, allowed_hours, eligible_courses, requirements_done, student_status

TERMS = 8                                         # 4 years x 2 terms
HOURS = CONFIG["max_hours"]                       # 18


def term_of(t: int) -> str:                       # terms 1, 3, 5, 7 = First; 2, 4, 6, 8 = Second
    return "FIRST" if t % 2 == 1 else "SECOND"


def normal_student(cat: Catalog, major: str) -> list[dict]:
    plan = cat.plans[major]
    codes = [c["code"] for c in plan]
    terms = range(1, TERMS + 1)
    keys = [(c, t) for c in codes for t in terms]                     # one variable per (course, term)
    col = {k: i for i, k in enumerate(keys)}
    rows, low, high = [], [], []

    def rule(coef: dict, lo: float, hi: float):                       # lo <= sum(coef * x) <= hi
        row = np.zeros(len(keys))
        for k, v in coef.items():
            row[col[k]] = v
        rows.append(row), low.append(lo), high.append(hi)

    for c in plan:                                                    # 1. once / at most once
        rule({(c["code"], t): 1 for t in terms}, 1 if c["type"] == "R" else 0, 1)
    for group, quota in CONFIG["elective_hours"].items():             # 2. exact elective hours
        rule({(c["code"], t): cat.hours[c["code"]] for c in plan
              if c["type"] == "E" and c["category"] == group for t in terms}, quota, quota)
    for t in terms:                                                   # 3. 18 hours every term
        rule({(c, t): cat.hours[c] for c in codes}, HOURS, HOURS)
    for c in codes:                                                   # 5. prerequisite earlier
        for pre in cat.prereqs.get(c, set()) & set(codes):
            for t in terms:
                rule({(c, t): 1, **{(pre, s): -1 for s in terms if s < t}}, -np.inf, 0)
    general, kind = {c["code"] for c in cat.plans[GENERAL]}, {c["code"]: c["type"] for c in plan}
    allowed = [cat.info[c]["term"] == term_of(t) and (t > 4 or c in general)      # 4. right term,
               and cat.info[c]["level"] <= (t + 1) // 2 + (kind[c] == "E")        # not a later year
               for c, t in keys]
    near_its_year = [abs((t + 1) // 2 - cat.info[c]["level"]) for c, t in keys]   # prefer its own year
    result = milp(near_its_year, integrality=np.ones(len(keys)), bounds=(0, np.array(allowed, float)),
                  constraints=LinearConstraint(np.array(rows), low, high))
    if result.x is None:
        raise ValueError(f"{major}: no plan of 8 terms x 18 hours exists")
    taken = [k for k in keys if result.x[col[k]] > 0.5]
    return [{"term": t, "term_name": TERM_NAMES[term_of(t)], "term_code": term_of(t),
             "courses": sorted(c for c, s in taken if s == t),
             "hours": sum(cat.hours[c] for c, s in taken if s == t)} for t in terms]


def check(cat: Catalog, major: str, terms: list[dict]) -> bool:
    """Replay the plan through the bylaw rules: every course eligible in its term,
    and the student graduates at the end."""
    records = []
    for t in terms:
        term, year_no = t["term_code"], (int(t["term"]) - 1) // 2
        status = student_status(records)
        eligible = set(eligible_courses(cat, status, major, term).code)
        if not set(t["courses"]) <= eligible or t["hours"] > allowed_hours(status, term)[1]:
            return False
        year = f"{2025 + year_no}/{2026 + year_no}"
        records += [{"code": c, "points": 4.0, "hours": cat.hours[c],
                     "term_index": data.term_index(year, term)} for c in t["courses"]]
    return requirements_done(cat, student_status(records), major)


def all_majors() -> dict:
    cat = Catalog(data.courses(), data.plan(), data.prerequisites())
    return {major: normal_student(cat, major) for major in cat.majors}


def markdown() -> str:
    """The scenario as a Markdown document (docs/Normal_Student_Scenario.md)."""
    info = data.courses().set_index("code")
    out = ["# Normal student scenario", "",
           "A student who never fails and registers **exactly 18 hours every term**, using only the "
           "courses offered in that term (First term / Second term timetables 2025/2026).",
           "Terms 1-4 (years 1-2) follow the general plan; the major starts in year 3. "
           "A mandatory course is never taken before its year (an elective at most one year early), and there is no summer.",
           "Generated by `python -m src.scenario`; `tests/test_rules.py` replays it through the "
           "bylaw rules (every course eligible in its term, graduation after term 8).", ""]
    for major, terms in all_majors().items():
        out += [f"## {major} — graduates after {len(terms)} terms"
                + f" ({sum(t['hours'] for t in terms)} hours)", "",
                "| Term | Courses | Hours |", "|---|---|---|"]
        out += [f"| {t['term']} · {t['term_name']} | "
                + "<br>".join(f"{c} {info.name_en[c]} ({info.hours[c]} h)" for c in t["courses"])
                + f" | {t['hours']} |" for t in terms]
        out.append("")
    return "\n".join(out)


if __name__ == "__main__":
    cat = Catalog(data.courses(), data.plan(), data.prerequisites())
    for major, terms in all_majors().items():
        print(major, "valid" if check(cat, major, terms) else "NOT VALID")
        for t in terms:
            print(f"  {t['term']:<4} {t['term_name']:<12} {t['hours']:>2}h  {' '.join(t['courses'])}")
