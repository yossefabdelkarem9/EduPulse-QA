"""Unit tests for the bylaw rules engine (rule IDs from docs/03_Bylaw_Rules_Reference.md)."""
import math

import pandas as pd
import pytest

from src.bylaw import Bylaw, term_key

COURSES = pd.DataFrame([
    # code, hours, dept, level
    ("MATH101", 3, "MATH", 1), ("MATH102", 3, "MATH", 1), ("CS141", 3, "CS", 1),
    ("CS241", 3, "CS", 2), ("CS211", 3, "CS", 2), ("HUM111", 2, "HUM", 1),
    ("HUM131", 2, "HUM", 1), ("HUM133", 2, "HUM", 1), ("CS311", 3, "CS", 3),
], columns=["course_code", "credit_hours", "dept", "level"]).assign(
    name_en=lambda d: d.course_code, name_ar=lambda d: d.course_code, term_offered="BOTH")

REQ = pd.DataFrame([
    (m, c, cat, t)
    for m in ["CS", "IS", "IT", "MM"]
    for c, cat, t in [("MATH101", "BASIC_SCI", "R"), ("MATH102", "BASIC_SCI", "R"),
                      ("CS141", "CORE", "R"), ("CS241", "CORE", "R"), ("CS211", "CORE", "R"),
                      ("HUM111", "HUM", "R"), ("HUM131", "HUM", "E"), ("HUM133", "HUM", "E")]
] + [("CS", "CS311", "SPEC", "R")], columns=["major", "course_code", "category", "req_type"])

PRE = pd.DataFrame([("ALL", "MATH102", "MATH101"), ("ALL", "CS241", "CS141"),
                    ("ALL", "CS211", "CS241"), ("CS", "CS311", "CS211")],
                   columns=["major", "course_code", "prereq_code"])


@pytest.fixture
def bylaw():
    return Bylaw(COURSES, REQ, PRE)


def records(rows):
    """rows: (course, letter, year, term)"""
    b = Bylaw(COURSES, REQ, PRE)
    out = []
    for course, letter, year, term in rows:
        out.append({"course_code": course, "points": b.points(letter) if letter != "W" else math.nan,
                    "credit_hours": int(COURSES.set_index("course_code").credit_hours[course]),
                    "academic_year": year, "term": term, "term_index": term_key(year, term)})
    return out


# ───────────── grades & GPA ─────────────
@pytest.mark.parametrize("mark,letter,points", [
    (95, "A", 4.0), (85, "A-", 3.7), (80, "B+", 3.3), (77, "B", 3.0), (70, "B-", 2.7),
    (65, "C+", 2.3), (60, "C", 2.0), (57, "C-", 1.7), (50, "D+", 1.3), (45, "D", 1.0), (44, "F", 0.0)])
def test_grade_scale_R14(bylaw, mark, letter, points):
    assert bylaw.letter(mark) == letter
    assert bylaw.points(letter) == points


def test_pass_and_conditional_R20_R21(bylaw):
    assert bylaw.is_pass(1.0) and not bylaw.is_pass(0.0)
    assert bylaw.is_conditional(1.7) and bylaw.is_conditional(1.0)
    assert not bylaw.is_conditional(2.0)


def test_cgpa_hand_calculation_R22(bylaw):
    recs = records([("MATH101", "A", "2024/2025", "FALL"),     # 4.0 x 3
                    ("HUM111", "C", "2024/2025", "FALL"),      # 2.0 x 2
                    ("CS141", "W", "2024/2025", "FALL")])      # W not counted
    cgpa, qp, hrs = bylaw.cgpa_from_records(recs)
    assert qp == pytest.approx(16.0) and hrs == 5
    assert cgpa == pytest.approx(16 / 5)


def test_retake_replaces_F_R30(bylaw):
    recs = records([("MATH101", "F", "2024/2025", "FALL"), ("HUM111", "B", "2024/2025", "FALL"),
                    ("MATH101", "B", "2024/2025", "SPRING")])
    cgpa, _, hrs = bylaw.cgpa_from_records(recs)
    assert hrs == 5                       # MATH101 counted once
    assert cgpa == pytest.approx(3.0)


def test_improvement_counts_only_if_higher_R31(bylaw):
    recs = records([("MATH101", "C-", "2024/2025", "FALL"), ("MATH101", "F", "2024/2025", "SPRING")])
    assert bylaw.cgpa_from_records(recs)[0] == pytest.approx(1.7)


def test_standing_and_level_R05_R23(bylaw):
    assert bylaw.standing(3.5)[0] == "B+"
    assert bylaw.standing(1.95)[1] == "Weak"
    assert [bylaw.level(h) for h in (0, 36, 71, 72, 108)] == [1, 2, 2, 3, 4]


# ───────────── registration ─────────────
def test_probation_not_in_first_term_R34(bylaw):
    first = records([("MATH101", "F", "2024/2025", "FALL"), ("HUM111", "D", "2024/2025", "FALL")])
    assert not bylaw.state_from_records("s", None, first).on_probation
    second = first + records([("CS141", "D", "2024/2025", "SPRING")])
    assert bylaw.state_from_records("s", None, second).on_probation


def test_allowed_hours_R10_R15_R16(bylaw):
    good = bylaw.state_from_records("s", None, records([("MATH101", "A", "2024/2025", "FALL")]))
    assert bylaw.allowed_hours(good, "FALL") == (12, 18)
    assert bylaw.allowed_hours(good, "SUMMER") == (0, 6)
    weak = bylaw.state_from_records("s", None, records([
        ("MATH101", "F", "2024/2025", "FALL"), ("CS141", "D", "2024/2025", "SPRING")]))
    assert bylaw.allowed_hours(weak, "FALL") == (12, 12)


def test_prerequisites_R12(bylaw):
    st = bylaw.state_from_records("s", None, records([("CS141", "F", "2024/2025", "FALL")]))
    codes = set(bylaw.eligible_courses(st, "SPRING").course_code)
    assert "CS241" not in codes           # CS141 not passed
    assert "MATH101" in codes and "CS141" in codes


def test_failed_course_is_mandatory_retake_R30(bylaw):
    st = bylaw.state_from_records("s", None, records([("CS141", "F", "2024/2025", "FALL")]))
    elig = bylaw.eligible_courses(st, "SPRING").set_index("course_code")
    assert elig.loc["CS141", "kind"] == "mandatory_retake"


def test_improvement_retake_only_below_2_R31_R32(bylaw):
    low = bylaw.state_from_records("s", None, records([
        ("MATH101", "C-", "2024/2025", "FALL"), ("CS141", "D", "2024/2025", "FALL"),
        ("HUM111", "C", "2024/2025", "FALL")]))
    kinds = bylaw.eligible_courses(low, "SPRING").set_index("course_code").kind
    assert kinds["MATH101"] == "improvement_retake" and kinds["CS141"] == "improvement_retake"
    assert "HUM111" not in kinds.index    # passed with C -> never retaken (R-32)

    high = bylaw.state_from_records("s", None, records([
        ("MATH101", "C-", "2024/2025", "FALL"), ("HUM111", "A", "2024/2025", "FALL"),
        ("CS141", "A", "2024/2025", "FALL")]))
    assert "MATH101" not in set(bylaw.eligible_courses(high, "SPRING").course_code)


def test_elective_quota(bylaw):
    cfg = dict(bylaw.cfg, elective_hours=dict(bylaw.cfg["elective_hours"], HUM=2))
    b = Bylaw(COURSES, REQ, PRE, cfg)
    st = b.state_from_records("s", None, records([("HUM131", "A", "2024/2025", "FALL")]))
    assert "HUM133" not in set(b.eligible_courses(st, "SPRING").course_code)


def test_major_specific_prerequisite(bylaw):
    assert bylaw.prereqs("CS311", "CS") == {"CS211"}
    assert bylaw.prereqs("MATH102", "IS") == {"MATH101"}


def test_term_offering_strict_R17():
    courses = COURSES.copy()
    courses.loc[courses.course_code == "HUM111", "term_offered"] = "FALL"
    b = Bylaw(courses, REQ, PRE, dict(Bylaw(COURSES, REQ, PRE).cfg, term_offering="strict"))
    st = b.state_from_records("s", None, [])
    assert "HUM111" in set(b.eligible_courses(st, "FALL").course_code)
    assert "HUM111" not in set(b.eligible_courses(st, "SPRING").course_code)
