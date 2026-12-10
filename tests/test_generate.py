"""Tests for the registration fill used by the synthetic data generator, and the schema."""
from src import data_loader as dl
from src import schema
from src.generate_data import fill_hours


def opt(code, hours, score):
    return {"course_code": code, "credit_hours": hours, "_score": score}


def test_fill_reaches_exact_load_when_greedy_would_not():
    # Greedy by score takes five 3 h courses (15 h) and stops at 17 - 15 = 2 h left only if
    # it already passed the 2 h course; the fill must find 3+3+3+3+3+2 = 17 exactly.
    options = [opt(f"C{i}", 3, 10 - i) for i in range(6)] + [opt("H1", 2, 0), opt("H2", 1, -1)]
    chosen = fill_hours(options, 17)
    assert sum(e["credit_hours"] for e in chosen) == 17


def test_fill_prefers_higher_scores_among_full_loads():
    options = [opt("A", 3, 5), opt("B", 3, 1), opt("C", 3, 4)]
    chosen = {e["course_code"] for e in fill_hours(options, 6)}
    assert chosen == {"A", "C"}


def test_fill_handles_zero_capacity():
    assert fill_hours([opt("A", 3, 1)], 0) == []


def test_loader_required_columns_come_from_schema():
    assert dl.REQUIRED_COLUMNS["students"] == ["student_id", "intake_year", "major", "status"]
    assert "points" in dl.REQUIRED_COLUMNS["enrollments"]
    dot = schema.erd_dot()
    assert "students -> enrollments" in dot and "courses -> prerequisites" in dot
