"""Tests for the bylaw rules and the advisor's CGPA arithmetic.  Run: python -m pytest"""
import pandas as pd
import pytest

from src.advisor import expected_cgpa, grade_needed
from src.rules import Catalog, POINTS, allowed_hours, cgpa, eligible_courses, letter_of, student_status

COURSES = pd.DataFrame([  # code, hours, level, term
    ("MATH101", 3, 1, "FALL"), ("MATH102", 3, 1, "SPRING"), ("CS141", 3, 1, "BOTH"),
    ("HUM111", 2, 1, "BOTH"), ("HUM131", 2, 1, "BOTH")],
    columns=["code", "hours", "level", "term"]).assign(name_en="x", name_ar="x")
PLAN = pd.DataFrame([("CS", "MATH101", "BASIC_SCI", "R"), ("CS", "MATH102", "BASIC_SCI", "R"),
                     ("CS", "CS141", "CORE", "R"), ("CS", "HUM111", "HUM", "R"),
                     ("CS", "HUM131", "HUM", "E")], columns=["major", "code", "category", "type"])
PREREQS = pd.DataFrame([("MATH102", "MATH101")], columns=["code", "prereq"])
CAT = Catalog(COURSES, PLAN, PREREQS)
HOURS = dict(zip(COURSES.code, COURSES.hours))


def records(*rows):
    """rows: (course, letter, term number)"""
    return [{"code": c, "points": POINTS[l], "hours": HOURS[c], "term_index": t} for c, l, t in rows]


def test_letters():
    assert [letter_of(m) for m in (95, 86, 76, 61, 55, 45, 44)] == ["A", "A-", "B", "C", "C-", "D", "F"]


def test_cgpa_by_hand():
    value, points, hours = cgpa(records(("MATH101", "A", 1), ("HUM111", "C", 1)))
    assert (points, hours) == (16.0, 5) and value == pytest.approx(16 / 5)


def test_retake_replaces_the_F():
    value, _, hours = cgpa(records(("MATH101", "F", 1), ("MATH101", "B", 2)))
    assert hours == 3 and value == 3.0


def test_probation_limits_hours_but_not_in_first_term():
    first = student_status(records(("MATH101", "F", 1)))
    assert not first["probation"] and allowed_hours(first) == (12, 18)
    second = student_status(records(("MATH101", "F", 1), ("CS141", "D", 2)))
    assert second["probation"] and allowed_hours(second) == (12, 12)


def test_prerequisite_and_term_offering():
    status = student_status(records(("MATH101", "F", 1)))
    spring = set(eligible_courses(CAT, status, "CS", "SPRING").code)
    assert "MATH102" not in spring          # prerequisite MATH101 not passed
    assert "MATH101" not in spring          # only offered in Fall
    fall = eligible_courses(CAT, status, "CS", "FALL").set_index("code")
    assert fall.loc["MATH101", "kind"] == "Retake (F)"


def test_improvement_retake_only_below_2():
    low = student_status(records(("MATH101", "C-", 1), ("CS141", "D", 1), ("HUM111", "C", 1)))
    kinds = eligible_courses(CAT, low, "CS", "FALL").set_index("code").kind
    assert kinds["MATH101"] == "Improve grade"
    assert "HUM111" not in kinds            # passed with C: never repeated
    good = student_status(records(("MATH101", "C-", 1), ("CS141", "A", 1), ("HUM111", "A", 1)))
    assert "MATH101" not in set(eligible_courses(CAT, good, "CS", "FALL").code)


def test_expected_cgpa_worked_example():
    """CGPA 1.86 over 87 h + retake F->C+, improve C-->B, two new courses -> about 2.04."""
    status = {"cgpa": 1.86, "points": 1.86 * 87, "gpa_hours": 87}
    plan = pd.DataFrame([
        {"kind": "Retake (F)", "hours": 3, "target_points": 2.3, "old_points": 0.0},
        {"kind": "Improve grade", "hours": 3, "target_points": 3.0, "old_points": 1.7},
        {"kind": "New", "hours": 3, "target_points": 2.7, "old_points": None},
        {"kind": "New", "hours": 2, "target_points": 3.3, "old_points": None}])
    assert expected_cgpa(status, plan) == pytest.approx((1.86 * 87 + 25.5) / 92)
    assert grade_needed(status, plan, 2.0) is not None
