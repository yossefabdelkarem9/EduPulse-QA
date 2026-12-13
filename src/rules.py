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


class Catalog:
    """The bylaw: courses, the study plan of each major and the prerequisites."""

    def __init__(self, courses: pd.DataFrame, plan: pd.DataFrame, prerequisites: pd.DataFrame):
        self.info = courses.set_index("code").to_dict("index")      # code -> name, hours, ...
        self.hours = {code: info["hours"] for code, info in self.info.items()}
        self.plans = {major: g.to_dict("records") for major, g in plan.groupby("major")}
        self.prereqs = prerequisites.groupby("code").prereq.apply(set).to_dict()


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
    return {
        "cgpa": value, "points": points, "gpa_hours": hours,
        "best": best, "passed": passed, "failed": set(best) - passed,
        "passed_hours": passed_hours,
        "level": min(4, 1 + passed_hours // 36),             # levels every 36 hours (Art. 5)
        "probation": terms >= 2 and value < CONFIG["probation_cgpa"],   # not in the first term
        "improvements_used": improvements,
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


def allowed_hours(status: dict) -> tuple[int, int]:
    """Art. 8 and 17: 12-18 hours, at most 12 on academic probation."""
    top = CONFIG["probation_max_hours"] if status["probation"] else CONFIG["max_hours"]
    return min(CONFIG["min_hours"], top), top


def eligible_courses(cat: Catalog, status: dict, major: str, term: str) -> pd.DataFrame:
    """Courses the student may register in `term`, each with its kind:
       'Retake (F)'    failed course — must be retaken (Art. 15)
       'Improve grade' passed with C-/D+/D, allowed only while CGPA < 2.0, max 4 (Art. 15)
       'New'           not taken yet, all prerequisites passed (Art. 8)
    Courses passed with C or better are never repeated."""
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
        if info["term"] not in (term, "BOTH"):               # not offered this term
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

