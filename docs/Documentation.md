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

**General course requirements (data analysis & ML) and where they are met:**

| Requirement | Where |
|---|---|
| Data understanding: dimensions, columns and types, first/last records, descriptive statistics | Overview → *Data explorer* |
| Data schema | Overview → *Data schema* (ERD drawn from the CSV headers) |
| Data cleaning (codes, categories, duplicates, invalid and missing values, IQR outliers) | `data.clean_enrollments`, Overview → *Data quality* |
| EDA: statistics, group-by, correlation, univariate / bivariate | Performance Analytics → *Overview*, *Explore & visualize* |
| Interactive visualization: user picks the column, chart type and filters | Performance Analytics → *Explore & visualize* |
| Preprocessing: StandardScaler, One-Hot encoding, feature engineering, imbalanced classes | `src/model.py` |
| ML: classification + regression, train/test split, tuning, no leakage, saved models | `src/model.py`, Performance Analytics → *Machine learning* |
| Ensemble learning compared with single models | Random Forest (bagging) and Gradient Boosting (boosting) vs Logistic/Linear Regression, Decision Tree, KNN |
| Model integration (prediction in the app) | Academic Advisor: risk severity and predicted next-term GPA |
| Clustering evaluation | Silhouette + Davies-Bouldin, PCA chart |
| Export | clean data CSV, metrics CSV, trained model `.joblib`, every chart as PNG |

## 2. Files (that's all of them)

```
app.py               the Streamlit interface — 5 pages
config.yaml          data folder + every bylaw number
src/data.py          reads and cleans the CSV files (the only file that touches data) + schema
src/rules.py         bylaw rules: grades, CGPA, probation, eligible courses, what is left to graduate
src/advisor.py       recommendation + expected CGPA + road to graduation
src/mining.py        the data-mining techniques
src/model.py         machine learning: risk (classification) + next-term GPA (regression)
src/scenario.py      checks the normal-student path (18 h every term, 8 terms) against the bylaw
src/generate_data.py synthetic students, grades, surveys, documents
tests/               rules, CGPA arithmetic, term separation, scenario, cleaning, models,
                     the advisor on real students (FULL=1 checks all 599 active students) and
                     an audit of every registration in the data (FULL=1: all 1,200 students)
docs/Team_Tasks.md   who is responsible for what (Arabic)
docs/Leader_Guide.md the leader's part explained line by line + team follow-up (Arabic)
docs/How_It_Works.md how the whole project fits together, with diagrams (Arabic)
docs/Normal_Student_Scenario.md   the reference plan of every major
data/bylaw/          the bylaw as 3 tables (courses, plan, prerequisites) + the normal path
data/synthetic/      generated data: students, enrollments, surveys, documents
data/raw/            original sources: bylaw PDF, courses Excel sheet, 2 timetables
```

Run: `pip install -r requirements.txt` then `streamlit run app.py`. Tests: `python -m pytest`.

## 3. Data

**Bylaw tables** (built from `كلية.xlsx`, the bylaw PDF and the two official timetables):

| File | Columns | Meaning |
|---|---|---|
| `courses.csv` | code, name_en, name_ar, hours, level, term | 113 courses; `term` = FIRST or SECOND (First term / Second term timetables 2025/2026) |
| `plan.csv` | major, code, category, type | which courses each major (CS, IS, IT, MM) needs; type R = mandatory, E = elective |
| `prerequisites.csv` | code, prereq | course → required course |
| `normal_path.csv` | major, term, code | the normal student's path, written by the team (checked by `src/scenario.py`) |

Every major needs 144 hours: mandatory HUM 10 + Basic Sciences 22 + Computing Core 36 + Specialization 18 + Projects 14, plus electives HUM 8 + Basic Sciences and Computing Core 12 together (bylaw 6 + 6) + Specialization 24.
Basic-science and core electives are counted **together** (`BASIC_SCI+CORE: 12` in `config.yaml`):
the general program of years 1-2 is the same for every major and gives CS 9 core hours (IS201,
IS231, then CS341 for CS441) and 3 basic-science hours — still 44 elective hours and 144 in all.

**Terms.** The academic year has a *First term*, a *Second term* and a *Summer* (stored as
`FIRST`, `SECOND`, `SUMMER`). Every course is offered in exactly **one** term, as in the
official 2025/2026 timetables, so registering for the First term never shows a Second-term
course and the other way round. Courses missing from the 2025/26 timetables keep the term of
the older timetables in `data/raw/`; electives that used to run in both terms were split
between the two (one line in `courses.csv` to change).

**Summer term.** Only for a student who is **behind**: a failed course not yet passed, or fewer
passed hours than 18 per regular term (registered less than 18 h, or on probation). Then up to
**9 hours**, no minimum (`summer_max_hours`). A student on track has **no summer**.
Assumption: every course of the plan can be offered in summer.

**General years.** Years 1-2 (the first 4 regular terms) are **general**: the student has no
major yet and follows the common plan (`GEN` = the level 1-2 courses of all majors, with the
type most majors give them). The major (CS / IS / IT / MM) starts in **year 3**
(`major_from_year`). The app shows "General (years 1-2)" for these students.
The study year = 2 regular terms per year (a summer belongs to the year that just ended).
**In years 1-2 a student never registers a course of a later year** (course level ≤ study
year: a first-year student never sees IS231 or any level-2 course). **From year 3** a mandatory
course is still never taken early, but an elective may be one year early (+1 level) — the
normal path uses this twice (CS452 for CS and MM421 for MM, year-4 electives in year 3).

**Normal-student path** (`data/bylaw/normal_path.csv`, shown in
[Normal_Student_Scenario.md](Normal_Student_Scenario.md)): a student who never fails and
registers exactly **18 hours every term** graduates after **4 years = 8 terms** in every major
(144 = 8 × 18, no summer). The path is written by the team — years 1-2 are the same general
program for everyone (72 hours), the major starts in year 3. `src/scenario.py` does not build
it; it **checks** it: the path is replayed term by term through the same rules as the advisor
(`eligible_courses`): 18 hours every term, every course offered in that term, prerequisites
passed before, no course of a later year (years 3-4: an elective at most one early), elective groups not over their hours, and
all graduation requirements met after term 8. All four majors are valid. It is a test, so any
change to the bylaw tables that breaks the path is caught.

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
lowers the next course. Years 1-2 use the general plan only and no course of a later year
(from year 3 an elective at most one early), and
60% of the students who are behind take a summer (`synthetic.summer_share`). The 2026 cohort
has finished only its First term — these are the first-year students the advisor plans the
Second term for. Result: 599 active, 468 graduated (8.3 regular terms on average), 133
dismissed; 48,923 enrollments, 2,321 of them in summers (775 students).

**Data cleaning** (`data.clean_enrollments`). Real registration exports are never clean, so the
generator writes about 1% of the rows with each kind of problem, and the data layer fixes them
before any page uses the data (Overview → *Data quality* shows the counts):

| Problem | Detection | Fix | Why |
|---|---|---|---|
| course code `cs141 ` | text differs from stripped upper case | strip + upper | otherwise the course is not found in the bylaw |
| term `First term`, `Term 2` | value not in FIRST/SECOND/SUMMER | map to one spelling | one category = one value |
| same row twice | `duplicated()` | drop | would be counted twice in the CGPA |
| mark 130 or −3 | outside 0..100 | treat as missing | typing error |
| missing mark | `isna()` | lowest mark of the letter grade | the letter is the official grade |
| very low marks | IQR rule (< Q1 − 1.5·IQR) | **kept**, only reported | they are real failures, not errors |

Counts in the current data: 49,412 rows in the file → 491 codes and 497 term names fixed,
489 duplicates removed, 163 invalid and 489 missing marks filled, 184 low outliers kept →
48,923 clean rows.

**Data audit** (`test_records_follow_the_bylaw`). Every registration in the data is replayed
in time order: at the moment it was made, the course had to be eligible for that student
(prerequisites already passed, offered in that term, not of a later year, right plan) and the
term within the allowed hours. All 48,923 registrations pass. The same test runs on real data,
so a broken export or a student registered against the rules is found at once.

## 4. Bylaw rules used (`src/rules.py`)

| Rule | Bylaw |
|---|---|
| Grade scale A (90+) = 4.0 … D (45–49) = 1.0, F (< 45) = 0 | Art. 14 |
| CGPA = Σ(points × hours) / Σ hours; a passed retake replaces the F | Art. 14, 15 |
| Load 12–18 hours per term; 12 max on probation | Art. 8, 17 |
| Probation: CGPA < 2.0 (not in the first term) | Art. 17 |
| A course needs its prerequisites passed | Art. 8 |
| A course is registered only in the term it is offered | timetables |
| Summer term: only for a student behind (failed course, or < 18 passed h per term); 0–9 hours | faculty decision (config) |
| Years 1-2 general (common plan), major from year 3 | faculty decision (config) |
| Never a course of a later year; from year 3 an elective at most one year early | faculty decision |
| Failed course must be retaken | Art. 15 |
| C-, D+, D may be retaken to improve, only while CGPA < 2.0, max 4 courses | Art. 15 |
| Courses passed with C or better are never repeated | Art. 10 |
| Electives stop when the group's elective hours are complete (HUM 8, BASIC_SCI+CORE 12, SPEC 24) | Art. 22 (basic science + core counted together) |

## 5. Data-mining techniques (`src/mining.py`)

### 5.1 Text mining — Quality Archive
- **Cleaning:** lowercase, unify Arabic letters (أ إ آ → ا, ة → ه, ى → ي), remove punctuation.
- **TF-IDF:** each document becomes a vector; a word weighs more when it is frequent in the
  document but rare in the archive.
- **Search = cosine similarity** between the query vector and every document vector; results
  sorted by score.
- **Naive Bayes** learns the document type (course specification, course report, exam,
  survey report, minutes) and suggests it on upload. Accuracy by 5-fold cross-validation: **82%**.

### 5.2 Clustering — K-Means
- One row per student: CGPA, average in math courses, average in programming courses, number
  of failed courses → standardized → K-Means. PCA only draws the result in 2-D.
- Quality: **silhouette score** (−1 … 1, higher = better separated) and **Davies-Bouldin index**
  (lower = better); k = 4 gives **0.37** and **0.94**.
- The 4 clusters match the planted profiles: high achievers (CGPA 3.36), programming-oriented
  (programming 2.84 > math 2.08), math-oriented (math 3.00 > programming 2.16), struggling (7.3 failed courses on average).

### 5.3 Association rules — Apriori (written from scratch)
- Transaction = one student; items = course outcomes `COURSE=High` (≥ B+), `Mid`, `Low` (< C).
- Apriori: count single items → join frequent itemsets into bigger candidates → drop
  candidates with an infrequent subset → keep those above minimum support.
- Rule A ⇒ B: **support** = P(A and B), **confidence** = P(B | A), **lift** = confidence / P(B).
- Example: `EE102=Low ⇒ MATH102=Low` (confidence 71%, lift 2.36) — a weak grade in Digital
  Circuits makes a weak grade in Mathematics 2 2.4× more likely than usual.

### 5.4 Course-taking sequences
- Pattern `A → B` = course A was taken in an earlier term than course B; a retake is its own
  item (`MATH102 (retake)`).
- **Support** = share of students who have the pattern. Computed separately for the top 25%
  and bottom 25% of students by CGPA; the table shows which orders are typical of each group
  (e.g. `MATH102 → MATH102 (retake)` appears only among weak students).

### 5.5 Descriptive statistics and visualization
Grade distribution, CGPA by major, hardest courses (lowest first-attempt average, fail rate),
average grade per term (line chart), correlation heatmap of the student variables, group-by
mean / median / std per major, and a chart builder where the user picks the chart (histogram,
box, scatter, bar, pie), the column and the filters (major, status).

## 5b. Machine learning — early warning (`src/model.py`)

**Problem.** After a student finishes a term, predict the next term:
1. **Risk** (binary classification): will the CGPA after next term be below 2.0? The predicted
   probability is shown as a severity: Low (< 30%), Medium (30–60%), High (≥ 60%).
2. **Next-term GPA** (regression).

**Dataset.** One row per student per term that has a next term (6,982 rows). Features —
engineered from the records known *at that moment*: CGPA, last term GPA, passed hours, failed
courses not yet passed, math average, programming average, terms done, probation flag, hours
registered next term, major. Targets come from the following term only, so there is no leakage.
The 80/20 split is **by student** (GroupShuffleSplit): no student is in both sets.

**Preprocessing.** StandardScaler on numbers (Logistic Regression and KNN depend on scale),
One-Hot encoding of the major, `class_weight="balanced"` because only 15% of the rows are at risk.

**Risk models (test set):**

| Model | Accuracy | Precision | Recall | F1 | ROC-AUC |
|---|---|---|---|---|---|
| Logistic Regression | 0.953 | 0.773 | 0.973 | 0.862 | 0.990 |
| Decision Tree | 0.942 | 0.733 | 0.968 | 0.834 | 0.975 |
| KNN | 0.948 | 0.840 | 0.810 | 0.825 | 0.974 |
| Random Forest (bagging, GridSearchCV) | 0.949 | 0.764 | 0.955 | 0.849 | 0.989 |
| **Gradient Boosting (boosting)** | **0.962** | 0.874 | 0.878 | **0.876** | 0.991 |

**Next-term GPA models (test set):**

| Model | MAE | RMSE | R² |
|---|---|---|---|
| Linear Regression | 0.342 | 0.445 | 0.771 |
| Decision Tree | 0.344 | 0.444 | 0.772 |
| Random Forest (bagging) | 0.323 | 0.424 | 0.792 |
| **Gradient Boosting (boosting)** | **0.321** | **0.419** | **0.796** |

**Choice and interpretation.** The best models are chosen by F1 (risk, because the classes are
imbalanced and accuracy would look high for a model that never predicts risk) and by RMSE
(GPA). Gradient Boosting wins both, but only by a little: permutation importance shows the
CGPA explains most of the risk, then the last term GPA and the programming average, so simple
models are already strong. **Limitations:** the data is synthetic, and next term's effort is
unknown, so the GPA error is about ±0.4. Both models are saved to `models/*.joblib` and can be
downloaded with the metrics from the app.

## 6. Academic advisor (`src/advisor.py`)

1. **Registration term** — set only in `config.yaml` (`next_term`: FIRST, SECOND or SUMMER),
   shown in a banner (e.g. *Second term 2026/2027*; the year comes from the latest records).
   Only courses offered in that term, never a course of a later year (from year 3 an elective
   at most one early); students in years 1-2 see
   general courses only. Summer: courses of both terms, 0-9 hours, and only for a student who
   is behind — otherwise the page says the student has no summer.
2. **Target grade** — every course starts at **B**; the student can change it
   ("what if I get A in this course?"). The *usual grade* column shows the average grade of all
   students in that course, mined from the records.
3. **Expected CGPA**:
   - new course: adds `grade × hours` points **and** `hours` hours;
   - retake: the better grade replaces the old one — adds `(new − old) × hours` points and **no** hours.
4. **Recommendation order** — the most important courses first, until the allowed hours are full:
   1. failed courses (the bylaw says they must be retaken);
   2. mandatory courses, and electives that are a prerequisite of a mandatory course — the
      course that **unlocks** the most remaining courses first (e.g. MATH102 opens 22 courses
      through its chain), then the lowest level;
   3. improvement retakes (only allowed while CGPA < 2.0) — biggest CGPA gain first.
      Improvement never pushes out a mandatory course;
   4. other electives — the group with the most hours still missing first (so a student with
      18 SPEC hours missing gets SPEC, not humanities), then the one students usually score
      highest in. An elective group stops once its hours are complete.

   If this leaves the plan below the minimum load (12 h), one less important course is swapped
   for a bigger one. A student who needs fewer than 12 hours to graduate is given only what is
   left. The column **Why** shows the reason of every course.
5. **Goal CGPA** — the lowest grade needed in every selected course to reach a goal (e.g. 2.0
   to leave probation).
6. **Model forecast** — the trained models show the student's risk next term (Low / Medium /
   High) and the GPA they usually get with the hours selected. The target grades are a what-if;
   the forecast is what the history says.
7. **Graduation progress** — one bar per requirement (mandatory hours and each elective group).
8. **Road to graduation** — the recommendation is repeated term after term (First → Second →
   Summer, grade B assumed; a summer only while the student is behind) until all requirements
   are met: how many terms and summers are left, the courses of each term and the final CGPA.
   For a student in years 1-2 it is the *road to the major* (until the general years end).

**Student Record page** — the student's history term by term: courses, mark, letter, passed /
failed / retake, the **prerequisites** of each course (to check at a glance that none was
taken before its prerequisite was passed), term GPA and the CGPA after each term, with a line
chart of both.

**Checked on every case:** `FULL=1 python -m pytest tests/test_advisor.py` runs the advisor on all
599 active students (and `TERM_TO_PLAN=FIRST` / `SUMMER` for the other terms). For each student it checks:
never above the maximum hours, only this term's courses, every failed course included, the
minimum load whenever it can be reached, no mandatory course left out while something less
important is taken, electives not beyond the missing hours, no course of a later year, no
summer for a student on track, and a path to graduation exists.

**Why a student can need one more term:** the degree is 144 hours = 8 × 18, so a student who
registered fewer than 18 hours in any term (or failed a course) cannot finish in 8 regular
terms. Example: 17 h and 16 h in two terms → 123 h after 7 terms → 141 h after the 8th; the
last 3 hours go to a **summer term** (the student is behind, so summer is allowed). The Road
to graduation shows it.

**Worked example:** CGPA 1.86 over 87 hours. Retake F → C+ (3 h), improve C- → B (3 h), two new
courses B- (3 h) and B+ (2 h): points = 161.8 + 6.9 + 3.9 + 8.1 + 6.6 = 187.3, hours = 87 + 5 = 92,
expected CGPA = **2.04** → leaves probation. (This is a unit test.)

## 7. Privacy

Only synthetic data is in the project. Real data needs the college's approval, uses
pseudonymous student IDs (no names or national IDs) and is placed in a separate folder chosen
in `config.yaml`. Surveys carry no student ID.

## 8. Team split

Who owns which file and function, what each member must do and explain: [Team_Tasks.md](Team_Tasks.md).
