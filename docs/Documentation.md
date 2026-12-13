# EduPulse QA — Project Documentation

Data Mining final project · Project 1: *Smart Quality Assurance Automation and Academic Advising System*
Faculty of Computers & Information, Assiut University

---

## 1. What the project asks, and where it is done

| Requirement (from the project description) | Where |
|---|---|
| Store, retrieve and analyze academic documents | **Quality Archive** page — `mining.search`, `mining.document_classifier` |
| Link the bylaw courses with each student's record and CGPA | `src/rules.py` (bylaw rules) + `data/bylaw/*.csv` |
| Recommend courses that improve the CGPA, given credit hours, prerequisites and bylaw rules | **Academic Advisor** page — `src/advisor.py` |
| Discover patterns in student performance | **Performance Analytics** — K-Means, Apriori |
| Discover course-taking sequences | **Performance Analytics** — sequential patterns |
| Synthetic data built on the bylaw structure | `src/generate_data.py` |
| Switch to real anonymized data without code changes | `data_dir` in `config.yaml` |
| Interface: Streamlit | `app.py` |

## 2. Files (that's all of them)

```
app.py               the Streamlit interface — 4 pages
config.yaml          data folder + every bylaw number
src/data.py          reads the CSV files (the only file that touches data)
src/rules.py         bylaw rules: grades, CGPA, probation, eligible courses
src/advisor.py       recommendation + expected CGPA
src/mining.py        the data-mining techniques
src/generate_data.py synthetic students, grades, surveys, documents
tests/test_rules.py  7 tests of the rules and the CGPA arithmetic
data/bylaw/          the bylaw as 3 tables: courses, plan, prerequisites
data/synthetic/      generated data: students, enrollments, surveys, documents
data/raw/            original sources: bylaw PDF, courses Excel sheet, 2 timetables
```

Run: `pip install -r requirements.txt` then `streamlit run app.py`. Tests: `python -m pytest`.

## 3. Data

**Bylaw tables** (built from `كلية.xlsx`, the bylaw PDF and the two official timetables):

| File | Columns | Meaning |
|---|---|---|
| `courses.csv` | code, name_en, name_ar, hours, level, term | 113 courses; `term` = FALL, SPRING or BOTH (taken from the timetables) |
| `plan.csv` | major, code, category, type | which courses each major (CS, IS, IT, MM) needs; type R = mandatory, E = elective |
| `prerequisites.csv` | code, prereq | course → required course |

Every major needs 144 hours: mandatory HUM 10 + Basic Sciences 22 + Computing Core 36 + Specialization 18 + Projects 14, plus electives HUM 8 + Basic Sciences 6 + Core 6 + Specialization 24.

**Student data** (synthetic, same columns if real):

| File | Columns |
|---|---|
| `students.csv` | student_id, intake_year, major, status (ACTIVE / GRADUATED / DISMISSED) |
| `enrollments.csv` | student_id, code, academic_year, term, mark, letter, points |
| `surveys.csv` | code, academic_year, term, q1 … q5 (1–5), comment — anonymous |
| `documents.csv` | doc_id, title, doc_type, code, academic_year, text |

**How the synthetic data is made** (`generate_data.py`): 1,200 students, intakes 2019–2026.
Each term the student registers with the **same rules as the advisor** (failed courses first,
then mandatory courses, max 18 hours or 12 on probation), so every record obeys the bylaw.
A grade is:

```
mark = 72 + 9·ability + 6·aptitude − 10·difficulty + 5·(prerequisite grade − 2.7) + noise
```

Patterns are planted on purpose so the analytics have something real to find: four student
profiles (strong / math-oriented / programming-oriented / struggling), math aptitude drives
MATH-PHYS-EE grades, programming aptitude drives CS-IS-IT-MM grades, and a weak prerequisite
lowers the next course. The 2026 cohort has finished only its first term — these are the
first-year students the advisor plans Spring for.

## 4. Bylaw rules used (`src/rules.py`)

| Rule | Bylaw |
|---|---|
| Grade scale A (90+) = 4.0 … D (45–49) = 1.0, F (< 45) = 0 | Art. 14 |
| CGPA = Σ(points × hours) / Σ hours; a passed retake replaces the F | Art. 14, 15 |
| Load 12–18 hours per term; 12 max on probation | Art. 8, 17 |
| Probation: CGPA < 2.0 (not in the first term) | Art. 17 |
| A course needs its prerequisites passed | Art. 8 |
| A course is registered only in the term it is offered | timetables |
| Failed course must be retaken | Art. 15 |
| C-, D+, D may be retaken to improve, only while CGPA < 2.0, max 4 courses | Art. 15 |
| Courses passed with C or better are never repeated | Art. 10 |
| Electives stop when the category's elective hours are complete | Art. 22 |

## 5. Data-mining techniques (`src/mining.py`)

### 5.1 Text mining — Quality Archive
- **Cleaning:** lowercase, unify Arabic letters (أ إ آ → ا, ة → ه, ى → ي), remove punctuation.
- **TF-IDF:** each document becomes a vector; a word weighs more when it is frequent in the
  document but rare in the archive.
- **Search = cosine similarity** between the query vector and every document vector; results
  sorted by score.
- **Naive Bayes** learns the document type (course specification, course report, exam,
  survey report, minutes) and suggests it on upload. Accuracy by 5-fold cross-validation: **89%**.

### 5.2 Clustering — K-Means
- One row per student: CGPA, average in math courses, average in programming courses, number
  of failed courses → standardized → K-Means. PCA only draws the result in 2-D.
- Quality: **silhouette score** (−1 … 1, higher = better separated); k = 4 gives **0.38**.
- The 4 clusters match the planted profiles: high achievers (CGPA 3.36), programming-oriented
  (programming 2.80 > math 2.12), math-oriented (math 2.97 > programming 2.01), struggling (6 failed courses on average).

### 5.3 Association rules — Apriori (written from scratch)
- Transaction = one student; items = course outcomes `COURSE=High` (≥ B+), `Mid`, `Low` (< C).
- Apriori: count single items → join frequent itemsets into bigger candidates → drop
  candidates with an infrequent subset → keep those above minimum support.
- Rule A ⇒ B: **support** = P(A and B), **confidence** = P(B | A), **lift** = confidence / P(B).
- Example: `CS141=Low ⇒ CS241=Low` (confidence 60%, lift 3.65) — weak in Programming
  Fundamentals is a 3.6× stronger warning sign for Object-Oriented Programming.

### 5.4 Course-taking sequences
- Pattern `A → B` = course A was taken in an earlier term than course B; a retake is its own
  item (`MATH102 (retake)`).
- **Support** = share of students who have the pattern. Computed separately for the top 25%
  and bottom 25% of students by CGPA; the table shows which orders are typical of each group
  (e.g. `MATH102 → MATH102 (retake)` appears only among weak students).

### 5.5 Descriptive statistics
Grade distribution, CGPA by major, hardest courses (lowest first-attempt average, fail rate).

## 6. Academic advisor (`src/advisor.py`)

1. **Eligible courses** — from the bylaw rules for the next term (Spring).
2. **Target grade** — every course starts at **B**; the student can change it
   ("what if I get A in this course?"). The *usual grade* column shows the average grade of all
   students in that course, mined from the records.
3. **Expected CGPA**:
   - new course: adds `grade × hours` points **and** `hours` hours;
   - retake: the better grade replaces the old one — adds `(new − old) × hours` points and **no** hours.
4. **Recommendation order** until the allowed hours are full: failed courses (must be retaken)
   → improvement retakes (biggest CGPA gain first) → mandatory courses (lowest level first)
   → electives with the highest usual grade (most likely to raise the CGPA).
5. **Goal CGPA** — the lowest grade needed in every selected course to reach a goal (e.g. 2.0
   to leave probation).

**Worked example:** CGPA 1.86 over 87 hours. Retake F → C+ (3 h), improve C- → B (3 h), two new
courses B- (3 h) and B+ (2 h): points = 161.8 + 6.9 + 3.9 + 8.1 + 6.6 = 187.3, hours = 87 + 5 = 92,
expected CGPA = **2.04** → leaves probation. (This is a unit test.)

## 7. Privacy

Only synthetic data is in the project. Real data needs the college's approval, uses
pseudonymous student IDs (no names or national IDs) and is placed in a separate folder chosen
in `config.yaml`. Surveys carry no student ID.

## 8. Team split (5 members)

| Member | Part to build and present |
|---|---|
| 1 | Data: bylaw tables, `data.py`, `generate_data.py`, switching to real data |
| 2 | Bylaw rules (`rules.py`) and tests |
| 3 | Quality Archive: TF-IDF search, Naive Bayes, surveys |
| 4 | Analytics: K-Means, Apriori, sequences |
| 5 | Academic Advisor (`advisor.py`) and the Streamlit interface |
