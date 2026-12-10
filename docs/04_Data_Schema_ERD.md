# Data Schema (ERD)

The app reads one CSV file per table from the folder in `config.yaml → data.dir`.
To use real data, export these tables with **at least the required columns**, put them in
`data/real/` and set `data.dir: data/real`. No code changes.

The schema is defined once in [`src/schema.py`](../src/schema.py): the loader checks the
required columns from it and the **Data Schema** page in the app draws the same ERD.

## Entity–relationship diagram

```mermaid
erDiagram
    STUDENTS ||--o{ ENROLLMENTS : takes
    COURSES  ||--o{ ENROLLMENTS : "is taken in"
    COURSES  ||--o{ REQUIREMENTS : "belongs to plan of a major"
    COURSES  ||--o{ PREREQUISITES : "has prerequisite"
    COURSES  ||--o{ PREREQUISITES : "is prerequisite of"
    COURSES  ||--o{ STUDY_PLAN : "scheduled for level/term"
    COURSES  ||--o{ SURVEYS : "evaluated by"
    COURSES  ||--o{ DOCUMENTS : "documented by"

    STUDENTS {
        string student_id PK "S2024-0153"
        string name "optional"
        enum   gender "optional M|F"
        date   birth_date "optional"
        int    intake_year
        enum   major "CS|IS|IT|MM, empty before 72 h"
        enum   status "ACTIVE|GRADUATED|DISMISSED|WITHDRAWN"
        string email "optional"
        float  high_school_pct "optional"
    }
    ENROLLMENTS {
        string student_id PK,FK
        string course_code PK,FK
        string academic_year PK "2025/2026"
        enum   term PK "FALL|SPRING|SUMMER"
        int    attempt "1 first time, 2+ retake"
        float  mark "0-100, empty for W"
        enum   letter "A..F or W"
        float  points "0.0-4.0, empty for W"
    }
    COURSES {
        string course_code PK "CS211"
        string name_ar
        string name_en
        int    credit_hours
        string dept
        int    level "1-4"
        enum   term_offered "FALL|SPRING|BOTH"
        string term_source "optional"
    }
    REQUIREMENTS {
        enum   major PK
        string course_code PK,FK
        enum   category "HUM|BASIC_SCI|CORE|SPEC|PROJECT"
        enum   req_type "R mandatory | E elective"
    }
    PREREQUISITES {
        enum   major PK "ALL or CS|IS|IT|MM"
        string course_code PK,FK
        string prereq_code PK,FK
    }
    STUDY_PLAN {
        enum   term PK
        int    level PK
        string course_code PK,FK
    }
    SURVEYS {
        string course_code FK
        string academic_year
        enum   term
        int    q1_to_q8 "Likert 1-5"
        string comment "optional"
    }
    DOCUMENTS {
        string doc_id PK
        string title
        enum   doc_type
        string department
        string course_code FK
        string academic_year
        string file_name
        string text
    }
```

## The two tables you fill for students

Only `students.csv` and `enrollments.csv` describe people; everything else is the bylaw
(imported from `كلية.xlsx` with `python -m src.import_bylaw`) or QA material.

### students.csv — one row per student

| Column | Required | Type | Example | Notes |
|---|---|---|---|---|
| student_id | ✓ | string | `S2024-0153` | Primary key. Use a pseudonymous ID in shared data. |
| name | | string | `مريم أحمد السيد` | Leave empty in anonymized data. |
| gender | | M / F | `F` | |
| birth_date | | date | `2006-03-14` | `YYYY-MM-DD` |
| intake_year | ✓ | int | `2024` | Year the student joined. |
| major | ✓ (may be empty) | CS / IS / IT / MM | `IS` | Empty until 72 passed hours (R-03). |
| status | ✓ | enum | `ACTIVE` | ACTIVE, GRADUATED, DISMISSED, WITHDRAWN. Only ACTIVE students appear in the advisor. |
| email | | string | | |
| high_school_pct | | float | `93.5` | |

### enrollments.csv — one row per student × course × term

| Column | Required | Type | Example | Notes |
|---|---|---|---|---|
| student_id | ✓ | FK → students | `S2024-0153` | |
| course_code | ✓ | FK → courses | `CS211` | Must exist in `courses.csv`. |
| academic_year | ✓ | string | `2025/2026` | |
| term | ✓ | enum | `SPRING` | FALL, SPRING, SUMMER |
| attempt | ✓ | int | `2` | 1 = first time; increases with each retake of the same course. |
| mark | ✓ (may be empty) | 0–100 | `78` | Empty for W. |
| letter | ✓ | A … F, W | `B` | From the grade scale in `config.yaml`. |
| points | ✓ (may be empty) | 0.0–4.0 | `3.0` | From the letter; empty for W. |

Primary key: `(student_id, course_code, academic_year, term)`.

Derived at load time (do **not** store): credit hours, department and level (joined from
`courses`), the term index, CGPA, passed hours, level and probation (computed by the rules
engine in `src/bylaw.py`).

## Adding one student

* **From the app:** the **Add Student** page — enter the profile, fill terms from the
  official timetable or upload a transcript CSV, edit marks, see the advisor plan and the
  best-case CGPA, then **Save to database** (appends to both CSVs).
* **By hand:** add one row to `students.csv` and one row per course to `enrollments.csv`
  with the columns above.

Transcript CSV accepted by the page:

```csv
academic_year,term,course_code,mark,letter
2025/2026,FALL,MATH101,82,
2025/2026,FALL,IT101,,W
2025/2026,SPRING,CS141,67,
```
