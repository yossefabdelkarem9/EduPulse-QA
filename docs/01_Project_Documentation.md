# EduPulse QA — Smart Quality Assurance Automation & Academic Advising System

**Course:** Data Mining — Final Project (Project 1)
**Context:** Faculty of Computers & Information, Assiut University (Credit-Hour Bylaw 2011)
**Version:** 2.0 (lean scope) — 2026-12-10

---

## 1. Overview

EduPulse QA is a **Streamlit** web application for the college Quality Assurance (QA) unit and academic advisors. It delivers the three outcomes required by the project description:

| # | Outcome | What the user gets | Data-mining concept applied |
|---|---------|--------------------|-----------------------------|
| 1 | **Electronic quality archive** | Upload, search, filter and retrieve QA documents; survey summaries. | Text mining: **TF-IDF + cosine similarity** (retrieval), **Naive Bayes** (document-type classification) |
| 2 | **Analytics dashboard** | Student-performance patterns and course-taking sequences. | **K-Means** clustering, **Apriori** association rules, **sequential pattern mining** |
| 3 | **Academic advisor** | Ranked courses that raise the student's CGPA the most, respecting prerequisites, term offering, credit hours and bylaw rules; editable target grades (what-if). | **Rule-based filtering** + expected-CGPA ranking (decision support) |

All data is **synthetic**, generated on the real structure of the Assiut FCI bylaw (real course codes, credit hours, prerequisites, grade scale). Real anonymized data can replace it by **changing one line in `config.yaml`** — no code changes.

## 2. Problem Statement

1. QA documents (course specifications, course reports, exams, survey reports, meeting minutes) are scattered and hard to retrieve during accreditation reviews.
2. Grade and survey data are not analyzed systematically, so difficult courses, weak prerequisite chains and struggling student groups are discovered late.
3. Course advising is manual; students — especially those near or under academic probation (CGPA < 2.0) — often do not register the combination of courses that best improves their CGPA.
4. Real student data is confidential, so a prototype must work on realistic synthetic data first.

## 3. Objectives & Success Criteria

| ID | Objective | Success criterion |
|----|-----------|-------------------|
| O1 | Searchable QA archive | Relevant document in the top-5 results for ≥ 80% of 15 test queries. |
| O2 | Discover performance patterns | Meaningful student clusters (silhouette ≥ 0.3) and association rules with lift > 1.2 that recover the patterns planted in the synthetic data. |
| O3 | Show the CGPA effect of any registration choice | The what-if CGPA matches hand calculation (unit-tested) for any set of courses and target grades. |
| O4 | Recommend GPA-improving courses | 100% of recommendations satisfy the bylaw rules (unit-tested); recommended plans give a higher expected CGPA than a naive plan. |
| O5 | Switchable data source | Real anonymized CSVs load by editing `config.yaml` only. |

## 4. Scope

**In scope:** bachelor program, 4 majors (CS, IS, IT, MM); synthetic students, grades, surveys and QA documents; one Streamlit app with three sections; notebooks documenting the data-mining work.

**Out of scope:** user accounts/login, integration with the university system, minor specialization, multi-semester graduation roadmap, official registration (the system advises; humans decide).

## 5. Users

| User | Uses |
|------|------|
| QA unit staff | Archive (upload, search, retrieve) and survey summaries. |
| Academic advisor | Student profile + course recommendations. |
| Department / college management | Analytics dashboard. |

No login: the app has a sidebar with the three sections. (Role management is unnecessary for a demo on synthetic data.)

## 6. Functional Requirements

### 6.1 Quality Archive
| ID | Requirement |
|----|-------------|
| FR-A1 | Upload a document (PDF / DOCX / TXT) with metadata: title, type, department, course code, academic year. |
| FR-A2 | Extract and store the document text automatically. |
| FR-A3 | Suggest the document type automatically (Naive Bayes on TF-IDF). |
| FR-A4 | Keyword search ranked by relevance (TF-IDF + cosine similarity), with metadata filters. |
| FR-A5 | View / download a document and see its top-5 most similar documents. |
| FR-A6 | Survey summary per course: average score per question and overall satisfaction. |

### 6.2 Analytics Dashboard
| ID | Requirement |
|----|-------------|
| FR-B1 | KPIs with filters (major, level, intake year): students, average CGPA, % on probation, pass rate. |
| FR-B2 | Course difficulty ranking: average grade points and fail rate per course. |
| FR-B3 | Student clusters (K-Means) with a profile for each cluster and a 2-D PCA chart. |
| FR-B4 | Association rules between course outcomes, e.g. `{MATH102=Low} ⇒ {CS201=Low}`, with support, confidence, lift. |
| FR-B5 | Frequent course-taking sequences, compared between high-CGPA and low-CGPA students. |
| FR-B6 | Prerequisite impact: how the grade in a prerequisite relates to the grade in the dependent course. |

### 6.3 Academic Advisor
| ID | Requirement |
|----|-------------|
| FR-C1 | Select a student → profile: major, level, passed hours, CGPA, standing, transcript. |
| FR-C2 | Show remaining degree requirements by category. |
| FR-C3 | Compute the eligible courses for the next semester using the bylaw rules (prerequisites, term offering, retake rules). |
| FR-C4 | Give every eligible course a target grade (default B, set in `config.yaml`) that the user can change per course; show the usual grade of all students in that course for reference. |
| FR-C5 | Given the desired credit hours (bounded by the bylaw: 12–18, or ≤ 12 on probation), recommend the course set with the highest expected CGPA, with a short reason per course; the user can tick/untick courses. |
| FR-C6 | Show current CGPA → expected CGPA for the selected courses and grades, and the minimum grade needed in each selected course to reach a goal CGPA. |

## 7. Non-Functional Requirements

* **Correctness:** every bylaw rule used by the advisor has a unit test; GPA calculation matches hand calculation.
* **Configurability:** all bylaw numbers (grade table, load limits, thresholds) live in `config.yaml`, not in code.
* **Performance:** a recommendation appears in < 2 s.
* **Reproducibility:** generator and models use a fixed random seed (42).
* **Usability:** clean, consistent Streamlit layout; any feature reachable in ≤ 3 clicks.
* **Privacy:** no real personal data in the repository.

## 8. Data Design

Data is stored as **CSV files** in one folder (`data/synthetic/` or `data/real/`). Documents are stored as files in `documents/` with a metadata CSV.

| File | Key columns | Source |
|------|-------------|--------|
| `courses.csv` | course_code, name_ar, credit_hours, dept, level, term_offered, term_source | `كلية.xlsx` + official timetables |
| `requirements.csv` | major, course_code, type (R = mandatory / E = elective), category | `كلية.xlsx` |
| `prerequisites.csv` | course_code, prereq_code | `كلية.xlsx` |
| `students.csv` | student_id (pseudonymous), intake_year, major, status (+ optional name, gender, birth_date, email, high_school_pct) | generator + Add Student page |
| `enrollments.csv` | student_id, course_code, year, term, attempt, mark (0–100), letter, points | generator |
| `surveys.csv` | course_code, year, term, q1…q8 (Likert 1–5) — anonymous | generator |
| `documents.csv` | doc_id, title, type, department, course_code, year, file_name, text | generator + uploads |

Full ERD and column reference: [04_Data_Schema_ERD.md](04_Data_Schema_ERD.md).

**Data access layer:** one module (`src/data_loader.py`) reads these files from the folder named in `config.yaml`. The rest of the code never reads files directly — this is what makes the synthetic → real switch a configuration change.

## 9. Synthetic Data

The generator must create data with **real, discoverable structure**, otherwise the mining results are meaningless.

* **Courses & rules:** imported from `كلية.xlsx` (≈ 120 courses, prerequisites, R/E per major) — real structure.
* **Students:** 2,000 students in 8 intake cohorts (2019–2026); the 2026 cohort has just finished its first term (first-years planning Spring). Each student has a hidden *ability* and two aptitudes (*math*, *programming*).
* **Grades:** `mark = 70 + 10·ability + 6·aptitude_match − 8·course_difficulty + 5·(prerequisite_grade − 2.5) + noise`, then converted to letter/points with the bylaw table.
* **Registration per semester:** follows the bylaw: failed courses first, then plan courses whose prerequisites are passed. As in reality, almost every student registers the **maximum load** (18 h, 12 h on probation; `synthetic.full_load_share` = 98 %), even while carrying failed courses; the load is filled exactly when the eligible courses allow it. Major declared after 72 hours; before that, when the common courses run out, students take courses of the department they intend to join.
* **Surveys:** 8 Likert questions per course offering, correlated with the course's average grade.
* **Documents:** ~100 short text documents from templates (course specifications from the bylaw course descriptions, course reports with real statistics from the synthetic grades, exam papers, survey reports, meeting minutes).

**Planted patterns** (e.g. weak MATH102 → weak CS201/CS311; strong programmers → CS major) are recorded in `ground_truth.md`, so in the report we can show the algorithms **rediscovered them** — a strong validation argument.

## 10. Methodology — CRISP-DM

| Phase | Work in this project | Output |
|-------|----------------------|--------|
| Business understanding | QA and advising problems, bylaw analysis | This document, [03_Bylaw_Rules_Reference.md](03_Bylaw_Rules_Reference.md) |
| Data understanding | EDA on synthetic data: distributions, fail rates, correlations | `notebooks/01_eda.ipynb` |
| Data preparation | Clean course codes, discretize grades (Low/Mid/High), build student features, transactions, sequences, TF-IDF matrix | `src/` + notebooks |
| Modeling | K-Means, Apriori, sequential patterns, Naive Bayes, TF-IDF retrieval | `notebooks/02–04` |
| Evaluation | Metrics in §14 vs. baselines and planted patterns | Notebooks + report |
| Deployment | Streamlit app using the saved models | `app.py` |

## 11. Module 1 — Quality Archive

**Pipeline:** upload → extract text (`pypdf` / `python-docx`) → clean (lowercase; Arabic normalization أ/إ/آ→ا, ة→ه, ى→ي; stop-word removal) → TF-IDF vector.

* **Search:** cosine similarity between the query vector and all document vectors; results filtered by metadata and sorted by score.
* **Similar documents:** the 5 documents with the highest cosine similarity.
* **Type suggestion:** Multinomial Naive Bayes trained on the labeled synthetic documents (evaluated with accuracy + confusion matrix).
* **Survey summary:** average per question and overall satisfaction per course, with a bar chart.

## 12. Module 2 — Performance & Sequence Analytics

**12.1 Student clustering — K-Means**
* Features per student: CGPA, average points in math courses, in programming courses, in humanities; number of failed courses; average semester load.
* Standardize → choose *k* with elbow + silhouette → name clusters from their centroids (e.g. "High achievers", "Strong in programming / weak in math", "Struggling").
* PCA to 2-D for visualization.

**12.2 Association rules — Apriori**
* One transaction per student; items are `COURSE=High` (≥ 3.3), `COURSE=Mid` (2.0–3.0), `COURSE=Low` (< 2.0).
* Apriori (implemented from scratch: level-wise candidate generation + pruning, support counted with transaction-id sets), min support ≈ 0.05, min confidence ≈ 0.6, keep lift > 1.2.
* Use: early-warning rules for advisors, e.g. `{MATH102=Low} ⇒ {CS201=Low}`.

**12.3 Course-taking sequences — sequential pattern mining**
* One sequence per student: the ordered list of semesters, each semester = the set of courses taken.
* Find frequent ordered patterns (PrefixSpan, implemented from scratch; retakes are separate items, e.g. `MATH102 → MATH102 (retake)`).
* Compare the frequent paths of students with CGPA ≥ 3.0 vs. CGPA < 2.0 (e.g. taking a course late, or together with its follow-up, is typical of weaker students).

**12.4 Prerequisite impact**
* For each prerequisite → course pair: correlation of grades and the fail rate in the course grouped by prerequisite grade. Shown as a table + chart.

## 13. Module 3 — GPA-Improvement Academic Advisor

**Step 1 — Eligible courses (rules, deterministic)** — see rule IDs in [03_Bylaw_Rules_Reference.md](03_Bylaw_Rules_Reference.md):
* not yet passed and part of the student's degree plan;
* offered in the target term (R-17) — taken from the official student timetables (Fall 2026/27, Spring 2024/25); all prerequisites passed (R-12);
* failed courses (F) are **mandatory retakes** and are always included first (R-30);
* courses passed with C-, D+ or D may be retaken for improvement **only if CGPA < 2.0**, max 4 (R-31); never courses passed with C or above (R-32);
* allowed hours: 12–18, max 12 on probation (R-10, R-15).

**Step 2 — Target grade (what-if, no prediction)**
* Every eligible course starts with the same target grade (default **B = 3.0**, `advisor.default_target_letter` in `config.yaml`). The student can change the default or any single course ("what if I get A in this course?").
* No grade is predicted for the student: an automatic prediction would anchor a student to their past (e.g. "you will get C-") instead of showing what effort can achieve. The usual grade of all students in each course is shown only as a reference.

**Step 3 — Expected CGPA effect**

With current quality points `QP` and GPA hours `H`:
* **New course:** adds `g·h` points and `h` hours (g = target grade points).
* **Retake:** replaces the old grade → adds `(g − p_old)·h` points and **no new hours**.

`Expected CGPA = (QP + Σ added points) / (H + Σ added hours)`

**Step 4 — Plan selection (greedy, explainable)**
1. Add all mandatory retakes.
2. Add the courses the official timetable schedules for the student's level in that term (`study_plan.csv`), and improvement retakes.
3. Within each group, rank eligible courses by their individual gain in expected CGPA (at the target grade); mandatory courses, prerequisites of mandatory courses and courses that unlock others get a small priority bonus, so graduation is not delayed.
4. Add courses in rank order while total hours ≤ the chosen credit hours.
5. Show each course with its reason (*mandatory retake*, *improvement retake*, *mandatory course*, *unlocks N courses*), its target grade and its CGPA contribution; the user can change the selection and grades and the expected CGPA updates instantly.
6. Goal mode: for a goal CGPA (e.g. 2.0 to leave probation) show the minimum grade needed in each selected course.

**Worked example.** IS student, 87 GPA hours, CGPA 1.86 (probation → max 12 h), F in MATH102 (3 h), C- in IS201 (3 h):

| Course | Reason | Target grade | Added points | Added hours |
|--------|--------|-----------|-------------:|------------:|
| MATH102 | Mandatory retake (F) | C+ (2.3) | +6.9 | 0 |
| IS201 | Improvement retake (C-) | B (3.0) | +3.9 | 0 |
| IS231 | Mandatory course | B- (2.7) | +8.1 | +3 |
| HUM232 | Mandatory course | B+ (3.3) | +6.6 | +2 |

Registered hours = 11 ≤ 12. Expected CGPA = (161.8 + 25.5) / (87 + 5) ≈ **2.04** → the student is expected to **leave probation**.

## 14. Evaluation

| Component | Metric | Target |
|-----------|--------|--------|
| Archive search | Hit@5 on 15 test queries | ≥ 80% |
| Document-type classifier | Accuracy, confusion matrix | ≥ 85% |
| Clustering | Silhouette; match with planted student groups | ≥ 0.3 |
| Association rules | Support / confidence / lift; planted rules recovered | Planted chains found |
| Advisor | Rule unit tests (prerequisites, term offering, retakes, loads); CGPA arithmetic vs. hand calculation | 100% pass |

## 15. Architecture & Technology

```
            Streamlit UI  (app.py + views/: Archive · Analytics · Advisor)
                                   │
          src/  archive.py · mining.py · advisor.py · bylaw.py
                                   │
                 src/data_loader.py  ← reads folder from config.yaml
                                   │
          data/synthetic/*.csv   or   data/real/*.csv     + documents/
```

```
EduPulse QA/
├── app.py                  # Streamlit entry (navigation)
├── views/                  # home.py · archive.py · analytics.py · advisor.py
├── src/
│   ├── data_loader.py      # the only place that reads data
│   ├── bylaw.py            # GPA calculation + bylaw rules (R-xx)
│   ├── import_bylaw.py     # كلية.xlsx → courses / requirements / prerequisites CSV
│   ├── generate_data.py    # synthetic students, grades, surveys (+ synthetic_documents.py)
│   ├── archive.py          # text extraction, TF-IDF search, Naive Bayes
│   ├── mining.py           # K-Means, Apriori, PrefixSpan, prerequisite impact
│   ├── advisor.py          # eligibility + expected CGPA + plan selection
│   └── ui.py               # shared Streamlit helpers
├── config.yaml             # data folder + bylaw numbers
├── data/  raw/ · synthetic/ · real/ (git-ignored)
├── models/                 # saved .joblib models (auto-trained)
├── notebooks/              # 01_eda · 02_mining · 03_advisor · 04_archive
├── tests/                  # test_bylaw.py · test_advisor.py
└── docs/
```

**Stack:** Python · Streamlit · pandas · NumPy · scikit-learn · Plotly / matplotlib / seaborn · openpyxl · PyYAML · pypdf · pytest. Apriori and PrefixSpan are implemented from scratch in `src/mining.py`.

**Switching data:**
```yaml
data_dir: data/synthetic      # change to data/real
```
Real data must follow the CSV columns in §8. Student IDs are replaced by pseudonymous codes before entering the folder; names and national IDs are never stored.

## 16. Privacy & Ethics

* Development and demo use synthetic data only; real data requires college approval and stays out of the repository.
* Dashboard hides groups with fewer than 5 students.
* Recommendations are **advisory**, each with a visible reason — the human advisor decides (bylaw Art. 10).

## 17. Assumptions & Open Questions

| # | Assumption (configurable) | To confirm with |
|---|---------------------------|-----------------|
| 1 | After a successful retake, the new grade **replaces** the old one in CGPA. | Course instructor / college |
| 2 | Maximum summer load = 6 hours. | College |
| 3 | Bylaw 2011 is the version in force. | College |

## 18. References

1. Assiut University, Faculty of Computers & Information — *Internal Bylaw, Bachelor Credit-Hour System*, 2011.
2. Han, J., Kamber, M., Pei, J. — *Data Mining: Concepts and Techniques*, 3rd ed., 2011.
3. Chapman, P. et al. — *CRISP-DM 1.0 Step-by-step Data Mining Guide*, 2000.
4. Agrawal, R., Srikant, R. — "Fast Algorithms for Mining Association Rules", VLDB 1994.
5. Pei, J. et al. — "PrefixSpan: Mining Sequential Patterns by Prefix-Projected Growth", ICDE 2001.
6. Romero, C., Ventura, S. — "Educational Data Mining and Learning Analytics: An updated survey", WIREs, 2020.
