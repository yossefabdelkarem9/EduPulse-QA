"""Bylaw rules engine: grades, GPA, academic standing and course eligibility.

Every rule is tagged with its ID from docs/03_Bylaw_Rules_Reference.md and every number
comes from config.yaml, so a bylaw change never needs a code change.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import pandas as pd

from src.config import bylaw_cfg

TERM_ORDER = {"FALL": 0, "SPRING": 1, "SUMMER": 2}
CATEGORIES = ["HUM", "BASIC_SCI", "CORE", "SPEC", "PROJECT"]


def term_key(year: str, term: str) -> int:
    """Sortable index of a term: '2024/2025' FALL -> 2024*3 + 0."""
    return int(str(year)[:4]) * 3 + TERM_ORDER[term]


def _valid(p) -> bool:
    return p is not None and not (isinstance(p, float) and math.isnan(p))


@dataclass
class StudentState:
    """Everything the rules need to know about one student at one point in time."""
    student_id: str
    major: str | None
    cgpa: float
    quality_points: float
    gpa_hours: float
    passed_hours: int
    level: int
    regular_terms: int
    on_probation: bool
    best_points: dict = field(default_factory=dict)     # course -> best points so far
    failed: set = field(default_factory=set)            # attempted, never passed
    improvement_used: int = 0                           # R-31 counter
    pass_points: float = 1.0                            # R-20 (set from config)

    @property
    def passed(self) -> set:
        return {c for c, p in self.best_points.items() if p >= self.pass_points}


class Bylaw:
    def __init__(self, courses: pd.DataFrame, requirements: pd.DataFrame,
                 prerequisites: pd.DataFrame, cfg: dict | None = None,
                 study_plan: pd.DataFrame | None = None):
        self.cfg = cfg or bylaw_cfg()
        # courses scheduled for each (term, level) in the official timetables
        self._timetable: dict = {}
        if study_plan is not None:
            for r in study_plan.itertuples():
                self._timetable.setdefault((r.term, int(r.level)), set()).add(r.course_code)
        self.course_info = courses.set_index("course_code").to_dict("index")
        self.hours = {c: int(v["credit_hours"]) for c, v in self.course_info.items()}
        self.requirements = requirements
        self._scale = sorted(self.cfg["grade_scale"], key=lambda r: -r[0])
        self._points = {letter: pts for _, letter, pts in self._scale}
        self._conditional = {self._points[l] for l in self.cfg["conditional_pass_letters"]}
        # plan: major -> {course: (category, req_type)}
        self._plans = {m: {r.course_code: (r.category, r.req_type) for r in g.itertuples()}
                       for m, g in requirements.groupby("major")}
        self._plans[None] = self._general_plan()
        self._prereq = self._build_prereq_index(prerequisites)

    # ───────────────────────── grades (R-14.1, R-20, R-21, R-23) ─────────────────────────
    def letter(self, mark: float) -> str:
        for minimum, letter, _ in self._scale:
            if mark >= minimum:
                return letter
        return "F"

    def points(self, letter: str) -> float | None:
        return self._points.get(letter)

    def letter_for_points(self, points: float) -> str:
        """Nearest letter to a (predicted, continuous) number of points."""
        return min(self._points, key=lambda l: abs(self._points[l] - points))

    def is_pass(self, points) -> bool:                               # R-20
        return _valid(points) and points >= self.cfg["pass_points"]

    def is_conditional(self, points) -> bool:                        # R-21
        return _valid(points) and points in self._conditional

    def standing(self, cgpa: float) -> tuple[str, str]:              # R-23
        for minimum, letter, desc in sorted(self.cfg["standing"], key=lambda r: -r[0]):
            if cgpa >= minimum - 1e-9:
                return letter, desc
        return "F", "Very Weak"

    def level(self, passed_hours: int) -> int:                       # R-05
        return 1 + sum(passed_hours >= t for t in self.cfg["level_thresholds"])

    # ───────────────────────────────── GPA (R-22, R-30, R-31) ─────────────────────────────────
    def cgpa_from_records(self, records: list[dict]) -> tuple[float, float, float]:
        """Return (cgpa, quality_points, gpa_hours).

        replace policy: each course counts once with its best result, so a passed retake
        replaces an F (R-30) and an improvement retake counts only if higher (R-31).
        W / IC / IP / AU have no points and are ignored (R-22).
        """
        graded = [r for r in records if _valid(r["points"])]
        if self.cfg["retake_policy"] == "average":
            rows = graded
        else:
            best: dict = {}
            for r in graded:
                if r["course_code"] not in best or r["points"] > best[r["course_code"]]["points"]:
                    best[r["course_code"]] = r
            rows = list(best.values())
        hrs = sum(r["credit_hours"] for r in rows)
        qp = sum(r["points"] * r["credit_hours"] for r in rows)
        return (qp / hrs if hrs else 0.0), qp, hrs

    def cgpa(self, enr: pd.DataFrame) -> tuple[float, float, float]:
        return self.cgpa_from_records(enr.to_dict("records"))

    @staticmethod
    def term_gpa(records: list[dict]) -> float:
        graded = [r for r in records if _valid(r["points"])]
        hrs = sum(r["credit_hours"] for r in graded)
        return sum(r["points"] * r["credit_hours"] for r in graded) / hrs if hrs else 0.0

    def state_from_records(self, student_id: str, major, records: list[dict]) -> StudentState:
        major = major if isinstance(major, str) and major else None
        cg, qp, hrs = self.cgpa_from_records(records)
        best: dict = {}
        improvement = 0
        for r in sorted(records, key=lambda r: r["term_index"]):
            if not _valid(r["points"]):
                continue
            c = r["course_code"]
            if c in best and self.is_pass(best[c]):
                improvement += 1                    # retaking an already passed course
            best[c] = max(best.get(c, -1.0), r["points"])
        passed_hours = sum(self.hours.get(c, 0) for c, p in best.items() if self.is_pass(p))
        regular_terms = len({(r["academic_year"], r["term"]) for r in records if r["term"] != "SUMMER"})
        return StudentState(
            student_id=student_id, major=major, cgpa=round(cg, 4), quality_points=qp,
            gpa_hours=hrs, passed_hours=passed_hours, level=self.level(passed_hours),
            regular_terms=regular_terms,
            on_probation=bool(regular_terms >= 2 and hrs > 0
                              and cg < self.cfg["probation_cgpa"]),          # R-34
            best_points=best, failed={c for c, p in best.items() if not self.is_pass(p)},
            improvement_used=improvement, pass_points=self.cfg["pass_points"],
        )

    def state(self, student_id: str, major, enr: pd.DataFrame) -> StudentState:
        return self.state_from_records(student_id, major, enr.to_dict("records"))

    # ─────────────────────────────── degree plan (R-01, R-04) ───────────────────────────────
    def _general_plan(self) -> dict:
        """Plan before a major is declared (< 72 h): courses common to all four majors."""
        req = self.requirements[self.requirements.category != "SPEC"]
        plan = {}
        for course, g in req.groupby("course_code"):
            if g.major.nunique() == 4:
                plan[course] = (g.category.iloc[0], "R" if (g.req_type == "R").all() else "E")
        return plan

    def plan(self, major: str | None) -> dict:
        return self._plans.get(major, self._plans[None])

    def _build_prereq_index(self, pre: pd.DataFrame) -> dict:
        index: dict = {}
        for course, g in pre.groupby("course_code"):
            common = set(g[g.major == "ALL"].prereq_code)
            union = set(g.prereq_code)
            for major in ["CS", "IS", "IT", "MM", None]:
                specific = set(g[g.major == major].prereq_code) if major else set()
                # major-specific rule, else common rule, else the strictest union
                index[(major, course)] = specific or common or union
        return index

    def prereqs(self, course: str, major: str | None) -> set:
        return self._prereq.get((major, course), set())

    # ──────────────────────────────── requirements progress ────────────────────────────────
    def _elective_done(self, st: StudentState) -> dict:
        done = dict.fromkeys(CATEGORIES, 0)
        for c, (cat, rtype) in self.plan(st.major).items():
            if rtype == "E" and self.is_pass(st.best_points.get(c)):
                done[cat] += self.hours[c]
        return done

    def requirements_progress(self, st: StudentState) -> pd.DataFrame:
        plan = self.plan(st.major)
        elec_done = self._elective_done(st)
        rows = []
        for cat in CATEGORIES:
            mand = [c for c, (k, t) in plan.items() if k == cat and t == "R"]
            has_elec = any(k == cat and t == "E" for k, t in plan.values())
            need = self.cfg["elective_hours"][cat] if has_elec else 0
            rows.append({
                "category": cat,
                "mandatory_done": sum(self.hours[c] for c in mand if c in st.passed),
                "mandatory_total": sum(self.hours[c] for c in mand),
                "elective_done": min(elec_done[cat], need), "elective_total": need,
                "mandatory_remaining": sorted(c for c in mand if c not in st.passed),
            })
        return pd.DataFrame(rows)

    def is_graduated(self, st: StudentState) -> bool:                 # R-01, R-06
        if st.major is None or st.cgpa < self.cfg["graduation_min_cgpa"]:
            return False
        prog = self.requirements_progress(st)
        return bool((prog.mandatory_done >= prog.mandatory_total).all()
                    and (prog.elective_done >= prog.elective_total).all()
                    and st.passed_hours >= self.cfg["total_hours"])

    # ─────────────────────────────── registration (R-10…R-17) ───────────────────────────────
    def allowed_hours(self, st: StudentState, term: str) -> tuple[int, int]:
        load = self.cfg["load"]
        if term == "SUMMER":
            return 0, load["summer_max"]                                        # R-16
        if st.on_probation:
            return min(load["min"], load["probation_max"]), load["probation_max"]  # R-15
        return load["min"], load["max"]                                         # R-10

    def eligible_list(self, st: StudentState, term: str) -> list[dict]:
        """Courses the student may register, labelled by kind:
        mandatory_retake (R-30) | improvement_retake (R-31) | new (R-12, R-17)
        | extra_elective (R-33).
        Courses passed with C or above are never offered again (R-32)."""
        plan = self.plan(st.major)
        passed = st.passed
        elec_done = self._elective_done(st)
        strict_term = self.cfg["term_offering"] == "strict"
        imp = self.cfg["improvement_retake"]
        can_improve = st.cgpa < imp["cgpa_below"] and st.improvement_used < imp["max_courses"]

        needed = self.needed_prerequisites(st)
        extra_ok = self.extra_electives_allowed(st)
        def offered_now(course):                                               # R-17
            offered = self.course_info[course]["term_offered"]
            return not strict_term or term == "SUMMER" or offered in (term, "BOTH")

        rows = [self._row(c, plan, "mandatory_retake", st.best_points[c])
                for c in sorted(st.failed) if offered_now(c)]
        candidates = list(plan.items()) + [(c, ("OTHER", "E")) for c in sorted(needed - plan.keys())]
        for course, (cat, rtype) in candidates:
            if course in st.failed:
                continue
            if course in passed:
                if can_improve and self.is_conditional(st.best_points[course]) and offered_now(course):
                    rows.append(self._row(course, plan, "improvement_retake", st.best_points[course]))
                continue
            kind = "new"
            if rtype == "E" and course not in needed and (
                    cat == "OTHER" or elec_done[cat] >= self.cfg["elective_hours"][cat]):
                if not extra_ok or cat == "OTHER":
                    continue                                # elective quota already met
                kind = "extra_elective"                     # R-33
            if not self.prereqs(course, st.major) <= passed:                    # R-12
                continue
            if not offered_now(course):
                continue
            row = self._row(course, plan, kind, None)
            row["needed_prereq"] = course in needed
            rows.append(row)
        scheduled = self.timetable_courses(term, st.level)
        for row in rows:
            row["in_timetable"] = row["course_code"] in scheduled
        return rows

    def timetable_courses(self, term: str, level: int) -> set:
        """Courses the timetable schedules for this level in this term."""
        return self._timetable.get((term, level), set())

    def extra_electives_allowed(self, st: StudentState) -> bool:
        """R-33: a student who completed every mandatory course but is below the graduation
        CGPA may take up to `extra_elective_hours` of new electives to raise the CGPA."""
        if st.major is None or st.cgpa >= self.cfg["graduation_min_cgpa"]:
            return False
        if any(c not in st.passed for c, (_, t) in self.plan(st.major).items() if t == "R"):
            return False
        return st.passed_hours - self.cfg["total_hours"] < self.cfg["extra_elective_hours"]

    def needed_prerequisites(self, st: StudentState) -> set:
        """Unpassed courses that are (transitively) prerequisites of a remaining mandatory
        course. They stay eligible even if they are electives whose quota is full —
        otherwise the student could never graduate."""
        plan = self.plan(st.major)
        stack = [c for c, (_, t) in plan.items() if t == "R" and c not in st.passed]
        needed: set = set()
        while stack:
            for p in self.prereqs(stack.pop(), st.major):
                if p not in st.passed and p not in needed:
                    needed.add(p)
                    stack.append(p)
        return needed

    def eligible_courses(self, st: StudentState, term: str) -> pd.DataFrame:
        cols = ["course_code", "name_en", "name_ar", "credit_hours", "category", "req_type",
                "kind", "prev_points", "needed_prereq", "in_timetable"]
        return pd.DataFrame(self.eligible_list(st, term), columns=cols)

    def _row(self, course, plan, kind, prev) -> dict:
        info = self.course_info[course]
        cat, rtype = plan.get(course, ("OTHER", "E"))
        return {"course_code": course, "name_en": info["name_en"], "name_ar": info["name_ar"],
                "credit_hours": int(info["credit_hours"]), "category": cat, "req_type": rtype,
                "kind": kind, "prev_points": prev, "needed_prereq": False, "in_timetable": False}

    def unlock_count(self, course: str, major: str | None) -> int:
        """How many plan courses list this course as a direct prerequisite."""
        return sum(course in self.prereqs(c, major) for c in self.plan(major))
