"""Unit tests for the advisor's CGPA arithmetic and plan selection."""
import pandas as pd
import pytest

from src.advisor import cgpa_effect, course_gain, select_plan
from src.bylaw import StudentState


def state(cgpa, hours):
    return StudentState(student_id="s", major="IS", cgpa=cgpa, quality_points=cgpa * hours,
                        gpa_hours=hours, passed_hours=int(hours), level=3, regular_terms=6,
                        on_probation=cgpa < 2)


def test_worked_example_from_documentation():
    """docs/01 §13: CGPA 1.86 over 87 h -> about 2.04 after the 4-course plan."""
    st = state(1.86, 87)
    plan = pd.DataFrame([
        {"kind": "mandatory_retake", "credit_hours": 3, "target": 2.3, "prev_points": 0.0},
        {"kind": "improvement_retake", "credit_hours": 3, "target": 3.0, "prev_points": 1.7},
        {"kind": "new", "credit_hours": 3, "target": 2.7, "prev_points": None},
        {"kind": "new", "credit_hours": 2, "target": 3.3, "prev_points": None},
    ])
    cgpa = cgpa_effect(st, plan)
    assert cgpa == pytest.approx((1.86 * 87 + 25.5) / 92)   # retakes add no GPA hours
    assert cgpa > 2.0


def test_lower_retake_grade_never_reduces_cgpa():
    st = state(1.9, 60)
    plan = pd.DataFrame([{"kind": "improvement_retake", "credit_hours": 3, "target": 1.0,
                          "prev_points": 1.7}])
    assert cgpa_effect(st, plan) == pytest.approx(1.9)


def test_new_course_helps_only_above_current_cgpa():
    st = state(3.2, 90)
    assert course_gain(st, "new", 3, 3.0, None, "replace") < 0
    assert course_gain(st, "new", 3, 4.0, None, "replace") > 0
    assert course_gain(st, "mandatory_retake", 3, 3.0, 0.0, "replace") > 0


def _cand():
    return pd.DataFrame([
        {"course_code": "MATH102", "credit_hours": 3, "kind": "mandatory_retake", "req_type": "R", "priority": -0.5},
        {"course_code": "IS231", "credit_hours": 3, "kind": "new", "req_type": "R", "priority": 0.05},
        {"course_code": "HUM232", "credit_hours": 2, "kind": "new", "req_type": "R", "priority": 0.04},
        {"course_code": "CS341", "credit_hours": 3, "kind": "new", "req_type": "E", "priority": 0.03},
        {"course_code": "IS211", "credit_hours": 3, "kind": "new", "req_type": "E", "priority": 0.01},
    ])


def test_plan_respects_hours_and_forces_retakes():
    plan = select_plan(_cand(), 9)
    assert plan.credit_hours.sum() <= 9
    assert "MATH102" in set(plan.course_code)        # forced even with low priority (R-30)
    assert list(plan.course_code) == ["MATH102", "IS231", "HUM232"]


def test_timetable_courses_come_before_other_courses():
    cand = _cand().assign(in_timetable=[False, False, False, True, False])
    plan = select_plan(cand, 9)
    assert list(plan.course_code) == ["MATH102", "CS341", "IS231"]   # retake, timetable, rest
