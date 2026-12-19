"""Tests for the bylaw rules and the advisor's CGPA arithmetic.  Run: python -m pytest"""
import pandas as pd
import pytest

from src.advisor import expected_cgpa, grade_needed
from src.rules import GENERAL, Catalog, POINTS, allowed_hours, cgpa, eligible_courses, letter_of, student_status

COURSES = pd.DataFrame([  # code, hours, level, term
    ("MATH101", 3, 1, "FIRST"), ("MATH102", 3, 1, "SECOND"), ("CS141", 3, 1, "FIRST"),
    ("HUM111", 2, 1, "FIRST"), ("HUM131", 2, 1, "FIRST")],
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
    second = set(eligible_courses(CAT, status, "CS", "SECOND").code)
    assert "MATH102" not in second          # prerequisite MATH101 not passed
    assert "MATH101" not in second          # only offered in the First term
    first = eligible_courses(CAT, status, "CS", "FIRST").set_index("code")
    assert first.loc["MATH101", "kind"] == "Retake (F)"


def test_improvement_retake_only_below_2():
    low = student_status(records(("MATH101", "C-", 1), ("CS141", "D", 1), ("HUM111", "C", 1)))
    kinds = eligible_courses(CAT, low, "CS", "FIRST").set_index("code").kind
    assert kinds["MATH101"] == "Improve grade"
    assert "HUM111" not in kinds            # passed with C: never repeated
    good = student_status(records(("MATH101", "C-", 1), ("CS141", "A", 1), ("HUM111", "A", 1)))
    assert "MATH101" not in set(eligible_courses(CAT, good, "CS", "FIRST").code)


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


# ── the real catalog: timetable terms and the normal-student scenario ──
from src import data, scenario                       # noqa: E402

REAL = Catalog(data.courses(), data.plan(), data.prerequisites())


def test_terms_are_fully_separated():
    """Every course is offered in exactly one term; registering for one term never
    shows a course of the other term."""
    assert set(data.courses().term) == {"FIRST", "SECOND"}
    term = data.courses().set_index("code").term
    nobody = student_status([])
    for t in ("FIRST", "SECOND"):
        for major in REAL.plans:
            shown = eligible_courses(REAL, nobody, major, t).code
            assert (term[shown] == t).all()


@pytest.mark.parametrize("major", ["CS", "IS", "IT", "MM"])
def test_normal_student_graduates_in_8_terms_of_18_hours(major):
    """144 hours = 4 years x 2 terms x 18 hours, no summer, in every major."""
    terms = scenario.normal_student(REAL, major)
    assert [t["hours"] for t in terms] == [18] * 8
    assert scenario.check(REAL, major, terms)       # every course eligible, graduated at the end


def test_major_starts_in_year_3():
    """Years 1-2 follow the general plan: no course of level 3 or 4, and no course of a major."""
    level = data.courses().set_index("code").level
    year_two = student_status([{"code": c, "points": 4.0, "hours": REAL.hours[c], "term_index": 1}
                               for c in ["IT101", "MATH101", "PHYS101", "EE101", "HUM111", "CS141",
                                         "MATH102", "PHYS102", "EE102", "HUM132", "HUM121", "HUM241",
                                         "HUM231", "HUM151", "HUM152", "IS231"]])
    assert year_two["level"] == 2 and year_two["regular_terms"] < 4
    for major in ("CS", "IS", "IT", "MM"):
        for term in ("FIRST", "SECOND", "SUMMER"):
            options = eligible_courses(REAL, year_two, major, term)
            assert (level[options.code] <= 2).all()        # prerequisites of the early electives not passed yet
            assert set(options.code) <= {c["code"] for c in REAL.plans[GENERAL]}


def test_summer_only_for_students_behind():
    """Summer: only after a failed course or fewer than 18 passed hours per term; then 0-9 hours,
    courses of both terms of the student's year."""
    def term(codes, points=4.0):
        return [{"code": c, "points": points, "hours": REAL.hours[c], "term_index": 1} for c in codes]
    on_track = student_status(term(["IT101", "MATH101", "PHYS101", "EE101", "HUM111", "HUM151", "HUM152"]))
    assert on_track["passed_hours"] == 18 and allowed_hours(on_track, "SUMMER") == (0, 0)
    assert eligible_courses(REAL, on_track, "CS", "SUMMER").empty
    failed = student_status(term(["IT101", "MATH101", "PHYS101", "EE101", "HUM151", "HUM152"]) + term(["HUM111"], 0.0))
    assert allowed_hours(failed, "SUMMER") == (0, 9)
    summer = eligible_courses(REAL, failed, "CS", "SUMMER")
    assert "HUM111" in set(summer.code)
    assert set(summer.level) == {1}                 # year 1: no course of year 2 (IS231 ...)
    behind = student_status(term(["IT101", "MATH101", "PHYS101", "EE101"]))   # 12 h only
    assert allowed_hours(behind, "SUMMER") == (0, 9)


def test_no_course_of_a_later_year():
    """Years 1-2: never a course of a later year. Years 3-4: never a mandatory course of a later
    year, an elective at most one year early."""
    first_year = student_status([])
    assert set(eligible_courses(REAL, first_year, "CS", "FIRST").level) == {1}
    for year_end in range(1, 4):                    # a student after 2, 4, 6 regular terms
        status = {**first_year, "regular_terms": 2 * year_end}
        for major in REAL.majors:
            for term in ("FIRST", "SECOND"):
                options = eligible_courses(REAL, status, major, term)
                year = year_end + 1
                early = (options.type == "E") & (year >= 3)
                assert (options.level <= year + early).all()
                assert (options[options.type == "R"].level <= year).all()


def test_cleaning_fixes_dirty_rows():
    raw = pd.DataFrame({"student_id": ["S1"] * 5, "academic_year": ["2025/2026"] * 5,
                        "code": ["cs141 ", "MATH101", "MATH101", "IT101", "EE101"],
                        "term": ["First term", "FIRST", "FIRST", "Term 2", "FIRST"],
                        "mark": [80, 70, 70, None, 130], "letter": ["B+", "B-", "B-", "C", "A"],
                        "points": [3.3, 2.7, 2.7, 2.0, 4.0]})
    clean, report = data.clean_enrollments(raw)
    assert list(clean.code) == ["CS141", "MATH101", "IT101", "EE101"]
    assert list(clean.term) == ["FIRST", "FIRST", "SECOND", "FIRST"]
    assert list(clean.mark) == [80, 70, 60, 90]     # missing / invalid -> lowest mark of the letter
    assert report["duplicate rows removed"] == 1 and report["invalid marks (outside 0-100)"] == 1
