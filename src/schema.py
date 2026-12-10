"""The data schema: every table (CSV file), its columns, keys and relations.

This is the single source of truth for
  * the columns data_loader checks when it reads a file (required columns),
  * the ERD drawn in the app (erd_dot) and documented in docs/04_Data_Schema_ERD.md,
  * the "Add student" page (which columns a new student / transcript row needs).

To move to real data, produce one CSV per table below with at least the required columns.
Optional columns may be left empty or omitted.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Column:
    name: str
    type: str                  # string | int | float | date | enum
    required: bool = True
    key: str = ""              # PK | FK | PK,FK
    ref: str = ""              # "table.column" for a foreign key
    desc: str = ""


TABLES: dict[str, list[Column]] = {
    "students": [
        Column("student_id", "string", key="PK", desc="Pseudonymous ID, e.g. S2024-0153"),
        Column("name", "string", False, desc="Full name (leave empty in anonymized data)"),
        Column("gender", "enum", False, desc="M | F"),
        Column("birth_date", "date", False, desc="YYYY-MM-DD"),
        Column("intake_year", "int", desc="Year the student joined, e.g. 2024"),
        Column("major", "enum", desc="CS | IS | IT | MM, empty before 72 passed hours (R-03)"),
        Column("status", "enum", desc="ACTIVE | GRADUATED | DISMISSED | WITHDRAWN"),
        Column("email", "string", False, desc="University e-mail"),
        Column("high_school_pct", "float", False, desc="Secondary-school total, %"),
    ],
    "courses": [
        Column("course_code", "string", key="PK", desc="e.g. CS211"),
        Column("name_ar", "string", desc="Arabic name"),
        Column("name_en", "string", desc="English name"),
        Column("credit_hours", "int", desc="1-3"),
        Column("dept", "string", desc="CS, IS, IT, MM, MATH, PHYS, EE, HUM, CE"),
        Column("level", "int", desc="1-4 (from the code)"),
        Column("term_offered", "enum", desc="FALL | SPRING | BOTH (R-17)"),
        Column("term_source", "string", False, desc="timetable | college decision"),
    ],
    "requirements": [
        Column("major", "enum", key="PK", desc="CS | IS | IT | MM"),
        Column("course_code", "string", key="PK,FK", ref="courses.course_code"),
        Column("category", "enum", desc="HUM | BASIC_SCI | CORE | SPEC | PROJECT"),
        Column("req_type", "enum", desc="R = mandatory, E = elective"),
    ],
    "prerequisites": [
        Column("major", "enum", key="PK", desc="ALL or CS | IS | IT | MM"),
        Column("course_code", "string", key="PK,FK", ref="courses.course_code"),
        Column("prereq_code", "string", key="PK,FK", ref="courses.course_code",
               desc="Must be passed first (R-12)"),
    ],
    "study_plan": [
        Column("term", "enum", key="PK", desc="FALL | SPRING"),
        Column("level", "int", key="PK", desc="1-4"),
        Column("course_code", "string", key="PK,FK", ref="courses.course_code",
               desc="Scheduled for this level in the official timetable"),
    ],
    "enrollments": [
        Column("student_id", "string", key="PK,FK", ref="students.student_id"),
        Column("course_code", "string", key="PK,FK", ref="courses.course_code"),
        Column("academic_year", "string", key="PK", desc="e.g. 2025/2026"),
        Column("term", "enum", key="PK", desc="FALL | SPRING | SUMMER"),
        Column("attempt", "int", desc="1 = first time, 2+ = retake"),
        Column("mark", "float", desc="0-100, empty for W"),
        Column("letter", "enum", desc="A … F, or W (withdrawn)"),
        Column("points", "float", desc="0.0-4.0 from the grade scale, empty for W"),
    ],
    "surveys": [
        Column("course_code", "string", key="FK", ref="courses.course_code"),
        Column("academic_year", "string"),
        Column("term", "enum"),
        Column("q1..q8", "int", False, desc="Likert 1-5 (anonymous)"),
        Column("comment", "string", False),
    ],
    "documents": [
        Column("doc_id", "string", key="PK"),
        Column("title", "string"),
        Column("doc_type", "enum"),
        Column("department", "string"),
        Column("course_code", "string", key="FK", ref="courses.course_code"),
        Column("academic_year", "string"),
        Column("file_name", "string"),
        Column("text", "string"),
    ],
}

# (parent, child, label) — one parent row has many child rows
RELATIONS = [
    ("students", "enrollments", "takes"),
    ("courses", "enrollments", "is taken in"),
    ("courses", "requirements", "belongs to plan"),
    ("courses", "prerequisites", "requires / is required by"),
    ("courses", "study_plan", "scheduled in"),
    ("courses", "surveys", "evaluated by"),
    ("courses", "documents", "documented by"),
]


def columns(table: str, required_only: bool = False) -> list[str]:
    return [c.name for c in TABLES[table] if c.required or not required_only]


def required_columns(table: str) -> list[str]:
    return [c for c in columns(table, required_only=True) if ".." not in c]


def erd_dot() -> str:
    """Graphviz DOT source of the ERD (rendered with st.graphviz_chart)."""
    def label(table: str) -> str:
        rows = "".join(
            f'<tr><td align="left">{"🔑 " if "PK" in c.key else ("🔗 " if "FK" in c.key else "")}'
            f'{"<b>" if c.required else "<i>"}{c.name}{"</b>" if c.required else "</i>"}</td>'
            f'<td align="left"><font color="#777777">{c.type}</font></td></tr>'
            for c in TABLES[table])
        return (f'<<table border="0" cellborder="1" cellspacing="0" cellpadding="4">'
                f'<tr><td colspan="2" bgcolor="#2a78d6"><font color="white"><b>{table}</b></font></td></tr>'
                f'{rows}</table>>')
    lines = ["digraph ERD {", "rankdir=LR; node [shape=plaintext fontname=Helvetica fontsize=11];",
             "edge [fontname=Helvetica fontsize=9 color=\"#888888\" arrowhead=crow arrowtail=tee dir=both];"]
    lines += [f"{t} [label={label(t)}];" for t in TABLES]
    lines += [f'{p} -> {c} [label="{lab}"];' for p, c, lab in RELATIONS]
    lines.append("}")
    return "\n".join(lines)
