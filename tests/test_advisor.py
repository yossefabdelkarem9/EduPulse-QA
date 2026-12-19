"""The advisor on real cases: every active student (a sample in the quick run), checked
against the rules the user asked for.  Run all students: FULL=1 python -m pytest tests/test_advisor.py
(TERM_TO_PLAN=FIRST or SUMMER checks the other terms)."""
import os

import pytest

from src import data
from src.advisor import graduation_path, plan_for
from src.rules import (Catalog, allowed_hours, eligible_courses, remaining_requirements, student_status, study_plan,
                       study_year, summer_allowed)

CAT = Catalog(data.courses(), data.plan(), data.prerequisites())
ENR = data.enrollments()
STUDENTS = data.students()
AVG = ENR.groupby("code").points.mean().to_dict()
TERM = data.courses().set_index("code").term
ACTIVE = STUDENTS[STUDENTS.status == "ACTIVE"]
SAMPLE = ACTIVE if os.environ.get("FULL") else ACTIVE.iloc[::15]
NEXT = os.environ.get("TERM_TO_PLAN", data.CONFIG["next_term"])
YEAR = data.registration_term(ENR)[0]


@pytest.mark.parametrize("sid,major", list(zip(SAMPLE.student_id, SAMPLE.major)))
def test_advisor_case(sid, major):
    records = ENR[ENR.student_id == sid].to_dict("records")
    status = student_status(records)
    plan = plan_for(CAT, status, major, NEXT, AVG)
    chosen = plan[plan.recommended].reset_index(drop=True)
    low, high = allowed_hours(status, NEXT)
    hours = chosen.hours.sum()
    left = remaining_requirements(CAT, status, study_plan(status, major, NEXT))

    assert hours <= high                                            # never above the maximum
    assert NEXT == "SUMMER" or (TERM[plan.code] == NEXT).all()      # only this term's courses
    failed = plan[plan.kind == "Retake (F)"]                        # failed courses first:
    if failed.hours.sum() <= high:                                  # all of them if they fit,
        assert set(failed.code) <= set(chosen.code)
    else:                                                           # else no failed course left
        taken_f = chosen[chosen.kind == "Retake (F)"].hours.sum()      # out that still fits
        assert failed[~failed.code.isin(chosen.code)].hours.min() > high - taken_f
    important = (plan.kind == "Retake (F)") | ((plan.kind == "New") & ((plan.type == "R") | plan.prereq_of_mandatory))
    if hours < low and left["hours"] >= low:                        # minimum load when possible:
        must = plan[important & plan.recommended].hours.sum()       # only if the failed / mandatory
        others = plan[~important].hours.tolist()                    # courses leave no way to reach it
        reachable = {must + a for a in [0] + others} | {must + a + b for k, a in enumerate(others) for b in others[k + 1:]}
        assert not any(low <= h <= high for h in reachable) or must > high
    # nothing less important is taken while a mandatory course that fits is left out
    room = high - plan[important & plan.recommended].hours.sum()
    skipped = plan[important & ~plan.recommended]
    assert skipped.empty or skipped.hours.min() > room
    # electives never go beyond what the student still needs (one course may cross the line),
    # except one extra elective when it is the only way to reach the minimum load
    plain = chosen[(chosen.kind == "New") & (chosen.type == "E") & ~chosen.prereq_of_mandatory]
    over = sum(max(g.hours.sum() - left["electives"][c], 0) for c, g in plain.groupby("category"))
    for category, g in plain.groupby("category"):
        crossed_once = g.hours.sum() - g.hours.max() <= left["electives"][category]
        assert crossed_once or hours - over < low       # extra only to reach the minimum load
    # following the advice the student always reaches graduation
    level = data.courses().set_index("code").level[plan.code].to_numpy()   # mandatory: never a later
    early = ((plan.type == "E") & (study_year(status, NEXT) >= 3)).to_numpy()  # year; years 3-4: elective 1 early
    assert (level <= study_year(status, NEXT) + early).all()
    if NEXT == "SUMMER" and not summer_allowed(status):             # on track: no summer
        assert plan.empty
    assert graduation_path(CAT, records, major, YEAR, NEXT, AVG) is not None


ALL = STUDENTS if os.environ.get("FULL") else STUDENTS.iloc[::10]


@pytest.mark.parametrize("sid,major", list(zip(ALL.student_id, ALL.major)))
def test_records_follow_the_bylaw(sid, major):
    """Every registration in the data was allowed at that moment: prerequisites passed before,
    offered in that term, not of a later year, within the hours."""
    records = ENR[ENR.student_id == sid].sort_values("term_index").to_dict("records")
    for t in sorted({r["term_index"] for r in records}):
        status = student_status([r for r in records if r["term_index"] < t])
        now = [r for r in records if r["term_index"] == t]
        allowed = set(eligible_courses(CAT, status, major, now[0]["term"]).code)
        assert {r["code"] for r in now} <= allowed, (sid, now[0]["academic_year"], now[0]["term"])
        assert sum(r["hours"] for r in now) <= allowed_hours(status, now[0]["term"])[1]
