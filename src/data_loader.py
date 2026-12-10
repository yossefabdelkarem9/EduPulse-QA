"""The ONLY module that reads data files.

All other modules ask this module for DataFrames, so switching from synthetic data to real
anonymized data is just a change of `data.dir` in config.yaml.
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import pandas as pd

from src import schema
from src.bylaw import Bylaw, term_key
from src.config import data_dir, documents_dir

REQUIRED_COLUMNS = {t: schema.required_columns(t) for t in
                    ("courses", "requirements", "prerequisites", "students", "enrollments",
                     "surveys", "documents")}


def _path(name: str) -> Path:
    return data_dir() / f"{name}.csv"


def data_ready() -> bool:
    return all(_path(n).exists() for n in REQUIRED_COLUMNS)


def _read(name: str, **kwargs) -> pd.DataFrame:
    path = _path(name)
    if not path.exists():
        raise FileNotFoundError(f"Missing data file: {path}")
    df = pd.read_csv(path, **kwargs)
    missing = set(REQUIRED_COLUMNS[name]) - set(df.columns)
    if missing:
        raise ValueError(f"{path.name} is missing columns: {sorted(missing)}")
    return df


@lru_cache(maxsize=None)
def load_courses() -> pd.DataFrame:
    return _read("courses")


@lru_cache(maxsize=None)
def load_requirements() -> pd.DataFrame:
    return _read("requirements")


@lru_cache(maxsize=None)
def load_prerequisites() -> pd.DataFrame:
    return _read("prerequisites")


@lru_cache(maxsize=None)
def load_study_plan() -> pd.DataFrame:
    """Optional: courses scheduled per (term, level) in the official timetables."""
    path = _path("study_plan")
    if not path.exists():
        return pd.DataFrame(columns=["term", "level", "course_code"])
    return pd.read_csv(path)


@lru_cache(maxsize=None)
def load_students() -> pd.DataFrame:
    return _read("students", dtype={"student_id": str})


@lru_cache(maxsize=None)
def load_enrollments() -> pd.DataFrame:
    """Enrollments enriched with credit hours, department, level and a sortable term index."""
    enr = _read("enrollments", dtype={"student_id": str})
    courses = load_courses()[["course_code", "credit_hours", "dept", "level"]]
    enr = enr.merge(courses, on="course_code", how="left")
    enr["term_index"] = [term_key(y, t) for y, t in zip(enr.academic_year, enr.term)]
    return enr


@lru_cache(maxsize=None)
def load_surveys() -> pd.DataFrame:
    return _read("surveys")


def load_documents() -> pd.DataFrame:
    """Not cached: the archive changes when users upload documents."""
    return _read("documents", dtype={"doc_id": str}).fillna("")


def save_documents(df: pd.DataFrame) -> None:
    df.to_csv(_path("documents"), index=False)


def add_student(student: dict, records: pd.DataFrame) -> None:
    """Append one student (students.csv) and their transcript (enrollments.csv)."""
    students = pd.read_csv(_path("students"), dtype={"student_id": str})
    if student["student_id"] in set(students.student_id):
        raise ValueError(f"Student {student['student_id']} already exists")
    students = pd.concat([students, pd.DataFrame([student])], ignore_index=True)
    students[[c for c in schema.columns("students") if c in students] +
             [c for c in students if c not in schema.columns("students")]].to_csv(
        _path("students"), index=False)
    cols = schema.columns("enrollments")
    rows = records.assign(student_id=student["student_id"])[cols]
    rows.to_csv(_path("enrollments"), mode="a", header=False, index=False)
    clear_cache()


def document_path(file_name: str) -> Path:
    return documents_dir() / file_name


@lru_cache(maxsize=None)
def get_bylaw() -> Bylaw:
    return Bylaw(load_courses(), load_requirements(), load_prerequisites(),
                 study_plan=load_study_plan())


def clear_cache() -> None:
    for fn in (load_courses, load_requirements, load_prerequisites, load_study_plan, load_students,
               load_enrollments, load_surveys, get_bylaw):
        fn.cache_clear()
