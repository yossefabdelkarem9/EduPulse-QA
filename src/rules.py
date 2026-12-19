"""Bylaw rules: grades, CGPA, academic standing and which courses a student may register.
Every number comes from config.yaml."""
import pandas as pd

from src.data import CONFIG

SCALE = sorted(CONFIG["grade_scale"], key=lambda row: -row[0])     # [min mark, letter, points]
POINTS = {letter: points for _, letter, points in SCALE}
LETTERS = [letter for _, letter, _ in SCALE]                       # A, A-, ..., F
POINTS_TO_LETTER = {points: letter for letter, points in POINTS.items()}


def letter_of(mark: float) -> str:
    """Mark out of 100 -> letter (Art. 14)."""
    for minimum, letter, _ in SCALE:
        if mark >= minimum:
            return letter
    return "F"


def nearest_letter(points: float) -> str:
    return min(POINTS, key=lambda l: abs(POINTS[l] - points))


GENERAL = "GEN"           # the common plan of years 1-2, before the student has a major


class Catalog:
    """The bylaw: courses, the study plan of each major and the prerequisites.
    plans["GEN"] is the general (common) plan of years 1-2: every course of level 1-2 of any
    major, with the type and category most majors give it."""

    def __init__(self, courses: pd.DataFrame, plan: pd.DataFrame, prerequisites: pd.DataFrame):
        self.info = courses.set_index("code").to_dict("index")      # code -> name, hours, ...
        self.hours = {code: info["hours"] for code, info in self.info.items()}
        # elective groups counted together in config (e.g. "BASIC_SCI+CORE") get that one name
        group = {part: key for key in CONFIG["elective_hours"] for part in key.split("+")}
        plan = plan.assign(category=plan.category.map(lambda c: group.get(c, c)))
        self.plans = {major: g.to_dict("records") for major, g in plan.groupby("major")}
        self.majors = sorted(self.plans)
        self.prereqs = prerequisites.groupby("code").prereq.apply(set).to_dict()
        general = plan[plan.code.map(lambda c: self.info[c]["level"]) < CONFIG["major_from_year"]]
        self.plans[GENERAL] = [{"major": GENERAL, "code": code, "category": g.category.mode()[0],
                                "type": g.type.mode()[0]} for code, g in general.groupby("code")]


def study_year(status: dict, term: str = "FIRST") -> int:
    """The student's study year for the next registration: 2 regular terms per year.
    A summer belongs to the year that just ended."""
    done = status["regular_terms"]
    return min(4, max(1, done // 2) if term == "SUMMER" else done // 2 + 1)


def study_plan(status: dict, major: str, term: str = "FIRST") -> str:
    """The plan the student follows now: the general plan in years 1-2 (first 4 regular terms),
    then their major."""
    return GENERAL if study_year(status, term) < CONFIG["major_from_year"] else major


def summer_allowed(status: dict) -> bool:
    """Summer is only for a student who is behind: a failed course not yet passed, or fewer
    passed hours than 18 per regular term. A student on track has no summer."""
    return bool(status["failed"]) or status["passed_hours"] < CONFIG["max_hours"] * status["regular_terms"]


def best_grades(records: list[dict]) -> dict:
    """Best points per course. A course counts once, with its best grade:
    a passed retake replaces the F (Art. 15)."""
    best = {}
    for r in records:
        best[r["code"]] = max(best.get(r["code"], -1.0), r["points"])
    return best


def cgpa(records: list[dict]) -> tuple[float, float, float]:
    """CGPA = sum(points x hours) / sum(hours) over each course's best grade (Art. 14).
    Returns (cgpa, total points, total hours)."""
    hours = {r["code"]: r["hours"] for r in records}
    best = best_grades(records)
    total_points = sum(best[c] * hours[c] for c in best)
    total_hours = sum(hours[c] for c in best)
    return (total_points / total_hours if total_hours else 0.0), total_points, total_hours


def student_status(records: list[dict]) -> dict:
    """Everything the rules need about a student, from their list of enrollments."""
    value, points, hours = cgpa(records)
    best = best_grades(records)
    passed = {c for c, p in best.items() if p >= 1.0}       # D (1.0) or better = passed
    course_hours = {r["code"]: r["hours"] for r in records}
    passed_hours = sum(course_hours[c] for c in passed)
    # improvement retakes used = courses taken again although the first attempt was passed
    first_grade, attempts = {}, {}
    for r in sorted(records, key=lambda r: r["term_index"]):
        first_grade.setdefault(r["code"], r["points"])
        attempts[r["code"]] = attempts.get(r["code"], 0) + 1
    improvements = sum(1 for c in attempts if attempts[c] > 1 and first_grade[c] >= 1.0)
    terms = len({r["term_index"] for r in records})
    regular_terms = len({r["term_index"] for r in records if r["term_index"] % 3 != 2})   # not summer
    return {
        "cgpa": value, "points": points, "gpa_hours": hours,
        "best": best, "passed": passed, "failed": set(best) - passed,
        "passed_hours": passed_hours,
        "level": min(4, 1 + passed_hours // 36),             # levels every 36 hours (Art. 5)
        "probation": terms >= 2 and value < CONFIG["probation_cgpa"],   # not in the first term
        "improvements_used": improvements,
        "regular_terms": regular_terms,
    }


def requirements_done(cat: Catalog, status: dict, major: str) -> bool:
    """Graduation: every mandatory course passed and every elective quota earned."""
    plan, passed = cat.plans[major], status["passed"]
    if any(c["code"] not in passed for c in plan if c["type"] == "R"):
        return False
    return all(elective_hours_done(cat, status, major).get(category, 0) >= needed
               for category, needed in CONFIG["elective_hours"].items())


def elective_hours_done(cat: Catalog, status: dict, major: str) -> dict:
    """Elective hours already earned in each category."""
    done = {}
    for c in cat.plans[major]:
        if c["type"] == "E" and c["code"] in status["passed"]:
            done[c["category"]] = done.get(c["category"], 0) + cat.hours[c["code"]]
    return done


def remaining_requirements(cat: Catalog, status: dict, major: str) -> dict:
    """What is left to graduate: mandatory courses not passed and elective hours per category."""
    done = elective_hours_done(cat, status, major)
    mandatory = [c["code"] for c in cat.plans[major] if c["type"] == "R" and c["code"] not in status["passed"]]
    electives = {k: max(v - done.get(k, 0), 0) for k, v in CONFIG["elective_hours"].items()}
    return {"mandatory": mandatory, "electives": electives,
            "hours": sum(cat.hours[c] for c in mandatory) + sum(electives.values())}


def unlocks(cat: Catalog, status: dict, major: str) -> dict:
    """How many remaining courses of the plan depend on each course, directly or through a chain
    (CS141 -> CS241 -> CS341 ...). A course that unlocks many others should not be delayed."""
    remaining = {c["code"] for c in cat.plans[major]} - status["passed"]
    needs = {c: cat.prereqs.get(c, set()) & remaining for c in remaining}

    def after(code, seen):
        for c, pre in needs.items():
            if code in pre and c not in seen:
                seen.add(c)
                after(c, seen)
        return seen
    return {c: len(after(c, set())) for c in remaining}


def allowed_hours(status: dict, term: str = "FIRST") -> tuple[int, int]:
    """Art. 8 and 17: 12-18 hours, at most 12 on academic probation.
    Summer term: no minimum, at most 9 hours, and only for a student who is behind."""
    top = CONFIG["probation_max_hours"] if status["probation"] else CONFIG["max_hours"]
    if term == "SUMMER":
        return 0, min(CONFIG["summer_max_hours"], top) if summer_allowed(status) else 0
    return min(CONFIG["min_hours"], top), top


def eligible_courses(cat: Catalog, status: dict, major: str, term: str) -> pd.DataFrame:
    """Courses the student may register in `term`, each with its kind:
       'Retake (F)'    failed course — must be retaken (Art. 15)
       'Improve grade' passed with C-/D+/D, allowed only while CGPA < 2.0, max 4 (Art. 15)
       'New'           not taken yet, all prerequisites passed (Art. 8)
    Courses passed with C or better are never repeated. In years 1-2 the student follows
    the general plan (no major yet) and never a course of a later year. From year 3 (the major):
    never a mandatory course of a later year, an elective at most one year early.
    Summer: only for a student who is behind; every course of the plan may be taken."""
    if term == "SUMMER" and not summer_allowed(status):
        return pd.DataFrame(columns=["code", "name_en", "name_ar", "hours", "level", "category",
                                     "type", "kind", "old_points", "prereq_of_mandatory"])
    major, year = study_plan(status, major, term), study_year(status, term)
    plan, passed, best = cat.plans[major], status["passed"], status["best"]
    in_plan = {c["code"] for c in plan}
    done = elective_hours_done(cat, status, major)       # electives stop once the quota is full
    # prerequisites of remaining mandatory courses are always allowed, even if elective
    needed = set().union(*[cat.prereqs.get(c["code"], set())
                           for c in plan if c["type"] == "R" and c["code"] not in passed])

    can_improve = (status["cgpa"] < CONFIG["probation_cgpa"]
                   and status["improvements_used"] < CONFIG["max_improvement_retakes"])
    rows = []
    for row in plan:
        code, info = row["code"], cat.info[row["code"]]
        if term != "SUMMER" and info["term"] != term:    # offered in the other term only (timetable)
            continue
        early = row["type"] == "E" and major != GENERAL  # years 3-4: an elective may be 1 year early
        if info["level"] > year + early:                 # never a course of a later year
            continue
        if code in status["failed"]:
            kind = "Retake (F)"
        elif code in passed:
            if not (can_improve and POINTS_TO_LETTER[best[code]] in CONFIG["conditional_letters"]):
                continue
            kind = "Improve grade"
        else:
            quota_full = done.get(row["category"], 0) >= CONFIG["elective_hours"].get(row["category"], 0)
            if row["type"] == "E" and quota_full and code not in needed:
                continue
            # a prerequisite that is not in this major's plan does not apply to this student
            if any(p in in_plan and p not in passed for p in cat.prereqs.get(code, ())):
                continue
            kind = "New"
        rows.append({"code": code, "name_en": info["name_en"], "name_ar": info["name_ar"],
                     "hours": info["hours"], "level": info["level"],
                     "category": row["category"], "type": row["type"], "kind": kind,
                     "old_points": best.get(code), "prereq_of_mandatory": code in needed})
    return pd.DataFrame(rows, columns=["code", "name_en", "name_ar", "hours", "level", "category",
                                       "type", "kind", "old_points", "prereq_of_mandatory"])

