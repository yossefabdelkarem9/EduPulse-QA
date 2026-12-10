"""Module 3 — GPA-improvement academic advisor (rule-based + what-if).

Step 1  eligible courses     bylaw rules engine: prerequisites, term offering, retake rules,
                             elective quotas, credit-hour limits
Step 2  target grade         every course starts at a default target grade (config.yaml,
                             e.g. B = 3.0); the student edits it ("what if I get A here?")
Step 3  effect on the CGPA   a new course adds points AND hours;
                             a retake replaces the old grade -> adds points, no new hours
Step 4  plan selection       mandatory retakes first (R-30), then the courses the official
                             timetable schedules for the student's level this term (and
                             improvement retakes), then the rest — each tier ordered by CGPA
                             gain + priority for mandatory / prerequisite / unlocking courses
"""
from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from src import data_loader as dl
from src.bylaw import StudentState
from src.config import get_config

RETAKES = {"mandatory_retake", "improvement_retake"}
PRIORITY_MANDATORY = 0.02     # so graduation is not delayed by electives only
PRIORITY_PER_UNLOCK = 0.005   # per plan course this course unlocks
PRIORITY_PER_LEVEL = 0.002    # earlier levels first (they open the later ones)


def advisor_cfg() -> dict:
    return get_config().get("advisor", {"default_target_letter": "B"})


@dataclass
class Recommendation:
    state: StudentState
    allowed: tuple[int, int]
    hours: int
    candidates: pd.DataFrame     # every eligible course with target grade, gain, reason
    plan: pd.DataFrame           # the selected courses
    expected_cgpa: float


def cgpa_effect(st: StudentState, rows: pd.DataFrame, policy: str = "replace") -> float:
    """Expected CGPA after taking `rows` (columns: kind, credit_hours, target, prev_points)."""
    qp, hrs = st.quality_points, st.gpa_hours
    for r in rows.itertuples():
        if r.kind not in RETAKES or policy == "average":
            qp += r.target * r.credit_hours
            hrs += r.credit_hours
        else:                                   # replaces the old grade (R-30 / R-31)
            qp += max(r.target - r.prev_points, 0) * r.credit_hours
    return qp / hrs if hrs else 0.0


def course_gain(st: StudentState, kind: str, hours: int, target: float, prev, policy: str) -> float:
    one = pd.DataFrame([{"kind": kind, "credit_hours": hours, "target": target, "prev_points": prev}])
    return cgpa_effect(st, one, policy) - st.cgpa


def reason(r, letter_of) -> str:
    if r.kind == "mandatory_retake":
        return "Failed before (F) — must be retaken; the new grade replaces the 0.0 without adding hours"
    if r.kind == "improvement_retake":
        return (f"Improvement retake of {letter_of(r.prev_points)} (allowed while CGPA < 2.0); "
                "only a higher grade counts, no extra hours")
    if r.kind == "extra_elective":
        return "Extra elective to raise the CGPA (bylaw Art. 10, max 6 extra hours)"
    parts = ["Mandatory course" if r.req_type == "R" else
             "Prerequisite of a mandatory course" if r.needed_prereq else "Elective"]
    if r.unlocks:
        parts.append(f"unlocks {r.unlocks} course{'s' if r.unlocks > 1 else ''}")
    if getattr(r, "in_timetable", False):
        parts.append("scheduled for your level this term")
    return ", ".join(parts)


class Advisor:
    def __init__(self):
        self.bylaw = dl.get_bylaw()
        self.enr = dl.load_enrollments()
        self.students = dl.load_students().set_index("student_id")
        self.policy = self.bylaw.cfg["retake_policy"]
        first = self.enr[(self.enr.attempt == 1) & self.enr.points.notna()]
        self.course_avg = first.groupby("course_code").points.mean().to_dict()
        self.default_letter = advisor_cfg()["default_target_letter"]

    def student_state(self, student_id: str) -> tuple[StudentState, pd.DataFrame]:
        history = self.enr[self.enr.student_id == student_id]
        return self.bylaw.state(student_id, self.students.loc[student_id, "major"], history), history

    def candidates(self, st: StudentState, term: str, targets: dict | None = None) -> pd.DataFrame:
        """Eligible courses with target grade (default or user-edited), gain and priority."""
        targets = targets or {}
        cand = self.bylaw.eligible_courses(st, term)
        if cand.empty:
            return cand.assign(target_letter=[], target=[], gain=[], unlocks=[], course_avg=[],
                               priority=[], reason=[])
        cand["target_letter"] = [targets.get(c, self.default_letter) for c in cand.course_code]
        cand["target"] = cand.target_letter.map(self.bylaw.points)
        cand["unlocks"] = [self.bylaw.unlock_count(c, st.major) for c in cand.course_code]
        cand["course_avg"] = cand.course_code.map(self.course_avg)
        cand["gain"] = [course_gain(st, r.kind, r.credit_hours, r.target, r.prev_points, self.policy)
                        for r in cand.itertuples()]
        level = cand.course_code.str.extract(r"(\d)")[0].astype(int)
        cand["priority"] = (cand.gain
                            + PRIORITY_MANDATORY * ((cand.req_type == "R") | cand.needed_prereq)
                            + PRIORITY_PER_UNLOCK * cand.unlocks
                            - PRIORITY_PER_LEVEL * level)
        cand["reason"] = [reason(r, self.bylaw.letter_for_points) for r in cand.itertuples()]
        return cand

    def recommend(self, student_id: str, hours: int | None = None, term: str | None = None,
                  targets: dict | None = None) -> Recommendation:
        st, _ = self.student_state(student_id)
        return self.plan_for(st, hours, term, targets)

    def state_from_history(self, student_id: str, major, history: pd.DataFrame) -> StudentState:
        """State of a student who is not in the data (typed in on the Add-student page)."""
        return self.bylaw.state(student_id, major, history)

    def plan_for(self, st: StudentState, hours: int | None = None, term: str | None = None,
                 targets: dict | None = None) -> Recommendation:
        term = term or get_config()["next_term"]["term"]
        lo, hi = self.bylaw.allowed_hours(st, term)
        hours = hi if hours is None else max(min(hours, hi), 0)
        cand = self.candidates(st, term, targets)
        plan = select_plan(cand, hours)
        expected = cgpa_effect(st, plan, self.policy) if len(plan) else st.cgpa
        return Recommendation(st, (lo, hi), hours, cand, plan, expected)


def best_case_cgpa(st: StudentState, bylaw, total_hours: int | None = None) -> float:
    """Upper bound of the graduation CGPA: A in every remaining course of the degree.
    Failed courses are retaken (the A replaces the F, no new hours); the other remaining
    hours are new courses."""
    total = total_hours or bylaw.cfg["total_hours"]
    top = max(p for _, _, p in bylaw.cfg["grade_scale"])
    failed_hours = sum(bylaw.hours.get(c, 0) for c in st.failed)
    failed_pts = sum((top - st.best_points[c]) * bylaw.hours.get(c, 0) for c in st.failed)
    new_hours = max(total - st.passed_hours - failed_hours, 0)
    qp = st.quality_points + failed_pts + top * new_hours
    hrs = st.gpa_hours + new_hours
    return qp / hrs if hrs else top


def select_plan(cand: pd.DataFrame, hours: int) -> pd.DataFrame:
    """1) mandatory retakes (R-30); 2) the courses the timetable schedules for the student's
    level this term, and improvement retakes; 3) everything else — by priority, while they fit."""
    if cand.empty:
        return cand
    timetable = cand.in_timetable if "in_timetable" in cand else False
    tier = pd.Series(2, index=cand.index)
    tier[timetable | (cand.kind == "improvement_retake")] = 1
    tier[cand.kind == "mandatory_retake"] = 0
    ordered = cand.assign(_tier=tier).sort_values(["_tier", "priority"], ascending=[True, False])
    chosen, used = [], 0
    for _, r in ordered.drop(columns="_tier").iterrows():
        if used + r.credit_hours <= hours:
            chosen.append(r)
            used += r.credit_hours
    return pd.DataFrame(chosen).reset_index(drop=True) if chosen else cand.iloc[0:0]
