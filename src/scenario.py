"""Reference scenario: the "normal" student who never fails and registers exactly 18 hours
every term — 4 years = 8 terms x 18 hours = 144 hours, no summer.

    python -m src.scenario            # checks the path of every major and prints it

The path itself is written by the team in data/bylaw/normal_path.csv (major, term, code):
years 1-2 are the same general program for everyone, the major starts in year 3.
This file does not build the path; it checks it against the bylaw rules, term by term,
with the same function the advisor uses (rules.eligible_courses):
    * 8 terms, exactly 18 hours each
    * every course eligible in its term: offered in that term, prerequisites passed before,
      never a course of a later year (years 3-4: an elective at most one early), elective
      groups not over their hours
    * all graduation requirements met at the end (144 hours)
The tests run this check, so a change to the bylaw tables that breaks the path is caught."""
from src import data
from src.data import CONFIG, TERM_NAMES
from src.rules import Catalog, allowed_hours, eligible_courses, requirements_done, student_status

TERMS = 8                                         # 4 years x 2 terms
HOURS = CONFIG["max_hours"]                       # 18


def term_of(t: int) -> str:                       # terms 1, 3, 5, 7 = First; 2, 4, 6, 8 = Second
    return "FIRST" if t % 2 == 1 else "SECOND"


def normal_student(cat: Catalog, major: str) -> list[dict]:
    """The path of one major, term by term, from data/bylaw/normal_path.csv."""
    path = data.normal_path()
    path = path[path.major == major]
    return [{"term": t, "term_name": TERM_NAMES[term_of(t)], "term_code": term_of(t),
             "courses": sorted(path[path.term == t].code),
             "hours": sum(cat.hours[c] for c in path[path.term == t].code)} for t in range(1, TERMS + 1)]


def problems(cat: Catalog, major: str, terms: list[dict]) -> list[str]:
    """Replay the path through the bylaw rules. Returns what is wrong (empty = valid)."""
    wrong, records = [], []
    for t in terms:
        status = student_status(records)
        if t["hours"] != HOURS:
            wrong.append(f"term {t['term']}: {t['hours']} hours, not {HOURS}")
        eligible = set(eligible_courses(cat, status, major, t["term_code"]).code)
        wrong += [f"term {t['term']}: {c} is not allowed then" for c in t["courses"] if c not in eligible]
        if t["hours"] > allowed_hours(status, t["term_code"])[1]:
            wrong.append(f"term {t['term']}: more than the allowed hours")
        year_no = (t["term"] - 1) // 2
        year = f"{2025 + year_no}/{2026 + year_no}"
        records += [{"code": c, "points": 4.0, "hours": cat.hours[c],
                     "term_index": data.term_index(year, t["term_code"])} for c in t["courses"]]
    if not requirements_done(cat, student_status(records), major):
        wrong.append("graduation requirements not complete after term 8")
    return wrong


def check(cat: Catalog, major: str, terms: list[dict]) -> bool:
    return not problems(cat, major, terms)


def all_majors() -> dict:
    cat = Catalog(data.courses(), data.plan(), data.prerequisites())
    return {major: normal_student(cat, major) for major in cat.majors}


def markdown() -> str:
    """The path as a Markdown document (docs/Normal_Student_Scenario.md)."""
    info = data.courses().set_index("code")
    out = ["# Normal student scenario", "",
           "A student who never fails and registers **exactly 18 hours every term**, using only the "
           "courses offered in that term (First term / Second term timetables).",
           "Years 1-2 are the same general program for every student; the major starts in year 3. "
           "There is no summer.",
           "Written in `data/bylaw/normal_path.csv`; `python -m src.scenario` and the tests replay it "
           "through the bylaw rules (every course eligible in its term, graduation after term 8).", ""]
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
        wrong = problems(cat, major, terms)
        print(major, "valid" if not wrong else "NOT VALID")
        for w in wrong:
            print("   ✗", w)
        for t in terms:
            print(f"  {t['term']:<4} {t['term_name']:<12} {t['hours']:>2}h  {' '.join(t['courses'])}")
