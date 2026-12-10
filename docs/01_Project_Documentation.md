# EduPulse QA — Smart Quality Assurance Automation & Academic Advising System

**Course:** Data Mining — Final Project (Project 1)
**Institution context:** Faculty of Computers & Information, Assiut University (Credit-Hour Bylaw, 2011)
**Document:** Project Documentation (Proposal + Software Requirements Specification + Data Mining Methodology)
**Version:** 1.0 — 2026-12-10

---

## Table of Contents

1. [Introduction](#1-introduction)
2. [Problem Statement & Motivation](#2-problem-statement--motivation)
3. [Objectives](#3-objectives)
4. [Scope](#4-scope)
5. [Stakeholders & User Roles](#5-stakeholders--user-roles)
6. [System Overview](#6-system-overview)
7. [Functional Requirements](#7-functional-requirements)
8. [Non-Functional Requirements](#8-non-functional-requirements)
9. [Data Design](#9-data-design)
10. [Synthetic Data Generation](#10-synthetic-data-generation)
11. [Data Mining Methodology (CRISP-DM)](#11-data-mining-methodology-crisp-dm)
12. [Module A — Electronic Quality Archive](#12-module-a--electronic-quality-archive)
13. [Module B — Student Performance Analytics](#13-module-b--student-performance-analytics)
14. [Module C — GPA-Improvement Academic Advisor](#14-module-c--gpa-improvement-academic-advisor)
15. [System Architecture](#15-system-architecture)
16. [Technology Stack](#16-technology-stack)
17. [Switching to Real Data Without Code Changes](#17-switching-to-real-data-without-code-changes)
18. [Privacy, Security & Ethics](#18-privacy-security--ethics)
19. [Evaluation Plan](#19-evaluation-plan)
20. [Risks & Mitigation](#20-risks--mitigation)
21. [Assumptions & Open Questions](#21-assumptions--open-questions)
22. [Glossary](#22-glossary)
23. [References](#23-references)

---

## 1. Introduction

Quality Assurance (QA) units in Egyptian faculties must maintain evidence for accreditation by **NAQAAE** (National Authority for Quality Assurance and Accreditation of Education): course specifications, course reports, exam samples, surveys, meeting minutes and program reports. At the same time, academic advisors must guide hundreds of students each semester through a credit-hour system with prerequisites, load limits, probation and retake rules.

**EduPulse QA** is a web application that unifies both needs and applies **data mining** to them:

* an **electronic quality archive** with intelligent search and automatic document classification;
* an **analytics dashboard** that discovers patterns in student performance and course-taking sequences;
* an **academic advisor** that recommends, for each student, the set of courses most likely to **raise the cumulative GPA (CGPA)** for the next semester, while strictly obeying the bylaw.

The system runs on **synthetic data** generated from the real structure of the Assiut FCI bylaw (144 credit hours, 4 majors, real course codes, real prerequisites and grade scale), and can switch to **real anonymized data** through configuration only.

## 2. Problem Statement & Motivation

| # | Problem today | Consequence |
|---|---------------|-------------|
| P1 | QA documents are scattered across emails, flash drives and paper files. | Evidence is hard to find during accreditation visits; duplicate and outdated versions. |
| P2 | No systematic analysis of grades and surveys. | Difficult courses, weak prerequisite chains and at-risk students are discovered late. |
| P3 | Course advising is manual and depends on the advisor's memory of the bylaw. | Students register courses that violate prerequisites/loads, or miss the courses that would best rescue their GPA (especially students near/under probation). |
| P4 | Real student data is confidential. | Prototypes cannot be built or demonstrated on real data. |

## 3. Objectives

| ID | Objective | Measurable target |
|----|-----------|-------------------|
| O1 | Build a searchable, classified QA document archive. | Search returns relevant documents in < 1 s for 1,000 documents; auto-classification accuracy ≥ 85% (macro-F1 ≥ 0.80). |
| O2 | Discover student-performance patterns. | Produce student clusters (silhouette ≥ 0.35), course association rules (lift > 1.2), frequent course sequences, and difficult/"bottleneck" courses. |
| O3 | Predict a student's grade in a course not yet taken. | MAE of predicted grade points ≤ 0.55 and better than a baseline by ≥ 15%. |
| O4 | Recommend a bylaw-compliant course plan that maximizes expected CGPA. | 100% of recommendations satisfy all bylaw rules (verified by unit tests); expected-CGPA gain ≥ the best rule-of-thumb baseline. |
| O5 | Protect privacy and allow real-data switching. | Zero real personal data in the repo; real data loads by changing `config.yaml` only. |

## 4. Scope

**In scope**
* Undergraduate bachelor program, all 4 majors (CS, IS, IT, MM), Bylaw 2011.
* Synthetic data: students, enrollments/grades, course surveys, QA documents.
* Three modules (Archive, Analytics, Advisor) in one Streamlit web app with role-based login.
* Offline model training scripts + notebooks documenting each data-mining experiment.

**Out of scope**
* Integration with the university's live student information system.
* Minor (secondary specialization) planning — data model supports it, advisor ignores it in v1.
* Postgraduate programs, payments, timetabling/room scheduling.
* Final official registration (the system *recommends*, the advisor/student *decides*).

## 5. Stakeholders & User Roles

| Role | Description | Main permissions |
|------|-------------|------------------|
| **QA Admin** | QA unit staff. | Upload/edit/delete documents, manage metadata, view all analytics, manage users. |
| **Faculty / Staff** | Course instructors, department heads. | Upload documents for own courses, search archive, view analytics for own department. |
| **Academic Advisor** | Faculty member assigned to students. | View assigned students' records, run the advisor, export advising report. |
| **Student** (demo) | Undergraduate student. | View own record and own recommendations only. |
| **Viewer / Auditor** | External accreditation reviewer. | Read-only access to the archive. |

## 6. System Overview

```
┌──────────────────────────── EduPulse QA (Streamlit) ────────────────────────────┐
│  Login & Roles                                                                   │
│ ┌──────────────────┐  ┌─────────────────────────┐  ┌──────────────────────────┐ │
│ │ A. Quality       │  │ B. Analytics Dashboard  │  │ C. Academic Advisor      │ │
│ │    Archive       │  │  - KPIs & distributions │  │  - Student profile       │ │
│ │  - Upload        │  │  - Student clustering   │  │  - Eligible courses      │ │
│ │  - Auto-classify │  │  - Association rules    │  │  - Grade prediction      │ │
│ │  - Search (TF-IDF│  │  - Sequential patterns  │  │  - Optimized plan        │ │
│ │    + similarity) │  │  - Bottleneck courses   │  │  - What-if CGPA simulator│ │
│ │  - Similar docs  │  │  - Survey analysis      │  │  - Explanations          │ │
│ └────────┬─────────┘  └───────────┬─────────────┘  └────────────┬─────────────┘ │
└──────────┼────────────────────────┼─────────────────────────────┼───────────────┘
           ▼                        ▼                             ▼
   ┌───────────────────────── Core Python package `edupulse/` ─────────────────────┐
   │ data access layer (repositories) · bylaw rules engine · mining · ml · nlp     │
   └───────────────────────────────────┬───────────────────────────────────────────┘
                                       ▼
          SQLite (synthetic or real-anonymized)  +  file storage for documents
          + config/bylaw.yaml + config/config.yaml + trained models (models/*.joblib)
```

## 7. Functional Requirements

Priority: **M** = Must, **S** = Should, **C** = Could (MoSCoW).

### 7.1 Common

| ID | Requirement | Pri |
|----|-------------|-----|
| FR-C1 | Users log in with username/password; passwords stored hashed (bcrypt). | M |
| FR-C2 | Pages and data are filtered by role (Section 5). | M |
| FR-C3 | Arabic + English course names are displayed; UI language English, RTL-safe Arabic text. | S |
| FR-C4 | All actions that change data are written to an audit log table. | S |

### 7.2 Module A — Quality Archive

| ID | Requirement | Pri |
|----|-------------|-----|
| FR-A1 | Upload PDF, DOCX, TXT documents with metadata: title, type, department, course code, academic year, semester, NAQAAE standard, tags. | M |
| FR-A2 | Extract text automatically from uploaded files and store it for indexing. | M |
| FR-A3 | **Auto-classify** document type (course specification, course report, exam paper, survey report, meeting minutes, program report, other) and suggest it to the user before saving. | M |
| FR-A4 | **Full-text search** ranked by relevance (TF-IDF + cosine similarity) with filters on metadata. | M |
| FR-A5 | Show **similar documents** for any document (top-5 by cosine similarity). | S |
| FR-A6 | Extract top keywords per document and show them as tags. | S |
| FR-A7 | Versioning: re-uploading a document with the same (type, course, year) creates a new version; old versions stay accessible. | S |
| FR-A8 | Archive completeness report: for each course & year, which required QA documents are missing (e.g. course report missing for CS 361, 2025/2026). | S |
| FR-A9 | Download original file; preview extracted text. | M |
| FR-A10 | Duplicate detection: warn when a new upload has cosine similarity > 0.95 with an existing document. | C |

### 7.3 Module B — Analytics Dashboard

| ID | Requirement | Pri |
|----|-------------|-----|
| FR-B1 | KPI cards: number of students, average CGPA, % on probation, pass rate, graduation-on-time rate. Filters: major, level, intake year, semester. | M |
| FR-B2 | Grade distributions per course; ranking of **difficult courses** (lowest mean points, highest fail rate). | M |
| FR-B3 | **Student clustering** (K-Means; compare with hierarchical/DBSCAN) with cluster profiles and 2D PCA plot. | M |
| FR-B4 | **Association rules** between course outcomes (e.g. `{MATH102=Low, CS201=Low} ⇒ {CS311=Low}`) with support, confidence, lift. | M |
| FR-B5 | **Sequential pattern mining** of course-taking order across semesters; compare paths of high- vs. low-CGPA students. | M |
| FR-B6 | **Prerequisite impact analysis:** correlation between prerequisite grade and dependent-course grade; flag "bottleneck" prerequisite chains. | S |
| FR-B7 | **At-risk student detection:** classifier that predicts probation next semester; list of students with risk score. | S |
| FR-B8 | **Survey analytics:** course-evaluation scores vs. grades; sentiment of open comments (Arabic/English keywords lexicon). | S |
| FR-B9 | Export any chart/table as PNG/CSV. | C |

### 7.4 Module C — Academic Advisor

| ID | Requirement | Pri |
|----|-------------|-----|
| FR-C-1 | Select a student → show profile: major, level, passed hours, CGPA, standing, probation status, transcript by semester. | M |
| FR-C-2 | Compute the **remaining degree requirements** by category (HUM, Basic Sciences, Computing core, Specialization, Projects) and mandatory/elective. | M |
| FR-C-3 | Compute the **eligible course set** for the target semester applying rules R-10…R-17, R-30…R-33 ([03_Bylaw_Rules_Reference.md](03_Bylaw_Rules_Reference.md)). | M |
| FR-C-4 | **Predict the grade** (points) the student would obtain in each eligible course, with a confidence interval. | M |
| FR-C-5 | **Optimize** the course plan: choose the combination of eligible courses that maximizes **expected CGPA** subject to the allowed credit-hour load and degree progress constraints. | M |
| FR-C-6 | User can set the desired credit hours (within allowed range); plan updates instantly. | M |
| FR-C-7 | **Explain** each recommendation (e.g. "Retake of F in MATH102 → replaces 0.0 points; predicted B (3.0); +0.21 CGPA"; "Unlocks 3 courses next term"). | M |
| FR-C-8 | **What-if simulator:** user picks courses and expected grades → shows resulting CGPA and standing. | S |
| FR-C-9 | Show alternative plans (top-3) and a "needs approval" list (R-13 exceptions, R-33 extra hours). | S |
| FR-C-10 | Export the advising report as PDF. | C |

## 8. Non-Functional Requirements

| ID | Category | Requirement |
|----|----------|-------------|
| NFR-1 | Performance | Advisor plan for one student in < 2 s; dashboard page load < 3 s with 2,000 students. |
| NFR-2 | Usability | A new user can produce a recommendation in ≤ 3 clicks; consistent layout and help tooltips. |
| NFR-3 | Correctness | Bylaw rules covered by unit tests (≥ 1 test per rule ID); GPA calculator matches hand calculation. |
| NFR-4 | Configurability | All bylaw numbers (loads, thresholds, grade table, retake policy) live in `config/bylaw.yaml`. |
| NFR-5 | Portability | Runs with `pip install -r requirements.txt && streamlit run app/Home.py` on Windows/Linux; optional Docker. |
| NFR-6 | Reproducibility | Synthetic data generator and all models use a fixed random seed; notebooks re-run end to end. |
| NFR-7 | Security | Hashed passwords, role checks on every page, no personal data in logs. |
| NFR-8 | Maintainability | PEP 8, type hints, docstrings; modules < 400 lines; README per package. |

## 9. Data Design

### 9.1 Entity–Relationship model

```
 departments 1──* courses *──* course_requirements (major, category, R/E)
                    │  \
                    │   *──* prerequisites (course → prereq, major)
                    │
 students 1──* enrollments *──1 course_offerings (course, year, term, instructor)
    │                                   │
    │                                   1──* survey_responses
    │
    └── student_term_summary (term GPA, CGPA, standing)   [derived]

 documents 1──* document_versions          users 1──* audit_log
```

### 9.2 Tables (data dictionary)

**`courses`**
| Column | Type | Description |
|--------|------|-------------|
| course_code (PK) | TEXT | Normalized code, e.g. `CS361`. |
| name_ar / name_en | TEXT | Arabic name (from xlsx), English name (translated). |
| credit_hours | INT | 1–3. |
| dept_prefix | TEXT | HUM, MATH, PHYS, EE, CS, IS, IT, MM, CE. |
| level | INT | First digit of code (1–4). |
| offered_terms | TEXT | `FALL`, `SPRING`, `BOTH`. |
| category | TEXT | HUM, BASIC_SCI, CORE_COMP, SPEC, PROJECT. |

**`course_requirements`** — (major, course_code, req_type ∈ {R, E}, category).
**`prerequisites`** — (course_code, prereq_code, major nullable = applies to all).

**`students`**
| Column | Type | Description |
|--------|------|-------------|
| student_id (PK) | TEXT | Pseudonymous ID (e.g. `S2023-0412`) — never a national ID. |
| intake_year | INT | Year of admission. |
| major | TEXT | NULL until 72 hours passed (R-03). |
| gender | TEXT | Optional, synthetic only, for fairness analysis. |
| hs_score | FLOAT | Secondary-school percentage (synthetic). |
| status | TEXT | ACTIVE, GRADUATED, DISMISSED, SUSPENDED. |

**`enrollments`**
| Column | Type | Description |
|--------|------|-------------|
| enrollment_id (PK) | INT | |
| student_id (FK) | TEXT | |
| course_code (FK) | TEXT | |
| academic_year | TEXT | e.g. `2024/2025`. |
| term | TEXT | FALL, SPRING, SUMMER. |
| attempt_no | INT | 1 = first, 2+ = retake. |
| coursework / final | FLOAT | out of 50 / 50. |
| total_mark | FLOAT | 0–100. |
| letter | TEXT | A…F, W, IC, IP, AU. |
| points | FLOAT | 0.0–4.0 (NULL for W/IC/IP/AU). |
| attendance_pct | FLOAT | |
| counts_in_gpa | BOOL | Derived from retake policy. |

**`survey_responses`** — (response_id, course_code, academic_year, term, q1…q10 Likert 1–5, comment_text, lang). No student ID stored (anonymous surveys).

**`documents`** — (doc_id, title, doc_type, predicted_type, dept, course_code, academic_year, term, naqaae_standard, tags, file_path, text_content, uploaded_by, uploaded_at, version, checksum).

**`users`** — (username, password_hash, role, dept, linked_student_id).

### 9.3 Data sources

| Source | Content | Used for |
|--------|---------|----------|
| `كلية.xlsx` (9 sheets) | Courses per category & major, credit hours, R/E status, term, prerequisites, grade table. | Seeding `courses`, `course_requirements`, `prerequisites`, `bylaw.yaml` grade table. |
| `لائحة أسيوط.pdf` | Articles 1–24 + course descriptions. | Rules engine; course descriptions are used as seed text for synthetic course-specification documents. |
| Synthetic generator | Students, enrollments, surveys, documents. | Everything else. |

## 10. Synthetic Data Generation

The generator (`edupulse/synth/`) produces realistic, **statistically structured** data so that mining algorithms find real-looking patterns (pure random data would make the project meaningless).

### 10.1 Student model
* Each student gets a latent **ability** θ ~ N(0, 1), a **math aptitude** and **programming aptitude** (correlated with θ, ρ ≈ 0.6), a **diligence** factor, and `hs_score` derived from θ.
* Intake cohorts: 2019–2025, ~300 students per cohort → **~2,100 students**.
* Major choice at 72 hours: probability depends on aptitudes (high programming → CS; etc.) with realistic shares (e.g. CS 35%, IS 25%, IT 25%, MM 15%).

### 10.2 Course model
* Each course gets a **difficulty** δ (MATH, CS211, CS311, CS441 harder; HUM easier) and a **skill profile** (math-heavy vs. programming-heavy vs. general).

### 10.3 Grade model
```
expected_mark = 70 + 10·θ + 6·skill_match(student, course) − 8·δ
              + 5·(prereq_points_avg − 2.5)         # prerequisite effect
              − 3·overload(credit_hours > 18)        # load effect
              + noise ~ N(0, 7)
total_mark = clip(expected_mark, 0, 100) → letter & points via bylaw table
```
This **plants known patterns** (prerequisite chains, aptitude clusters, overload penalty) that the mining modules must rediscover — giving us **ground truth** to validate the algorithms. This is an important academic point for the report.

### 10.4 Registration simulation (per semester)
1. Determine allowed load (12–18; ≤12 if on probation).
2. Mandatory failed courses first (R-30), then courses of the study plan for the current level whose prerequisites are passed, then electives (random, weighted by popularity).
3. Some noise: 3% withdrawals (`W`), 1% incomplete (`IC`), realistic summer participation (~25%).
4. After grades: update CGPA, standing, probation counter, dismissal/graduation.

### 10.5 Surveys & documents
* **Surveys:** 10 Likert items per course offering (teaching quality, materials, assessment fairness, workload…), scores correlated with course mean grade and instructor effect; short comments from Arabic/English templates with positive/negative phrases.
* **Documents (~600):** generated from templates per type (course specification built from the real course description in the bylaw PDF; course report including real computed statistics from the synthetic grades; exam papers; meeting minutes; survey reports). Rendered to PDF/DOCX with `reportlab`/`python-docx` so the upload/extraction pipeline is exercised realistically.

### 10.6 Validation of synthetic data
* Grade distribution resembles a typical university distribution (mean ≈ 2.6–2.8 points, fail rate 8–15%).
* No rule violation: generator output passes the same rules engine used by the advisor.
* Report includes these sanity plots.

## 11. Data Mining Methodology (CRISP-DM)

| CRISP-DM phase | What we do in EduPulse QA | Deliverable |
|----------------|---------------------------|-------------|
| 1. Business understanding | QA & advising problems (Sec. 2), objectives O1–O5, bylaw analysis. | This document, `03_Bylaw_Rules_Reference.md` |
| 2. Data understanding | Parse xlsx/PDF, explore synthetic data (EDA): distributions, correlations, missing values. | `notebooks/01_eda.ipynb` |
| 3. Data preparation | Code normalization, cleaning, feature engineering (student × course features), discretization of grades (Low/Med/High) for rules, transactions & sequences construction, TF-IDF for text. | `edupulse/features/`, `notebooks/02_preprocessing.ipynb` |
| 4. Modeling | Classification (documents, at-risk), regression (grade prediction), clustering, association rules, sequential patterns, optimization. | `notebooks/03…07`, `edupulse/mining/`, `edupulse/ml/` |
| 5. Evaluation | Metrics in Sec. 19; comparison against baselines; recovery of planted patterns. | `notebooks/08_evaluation.ipynb`, report chapter |
| 6. Deployment | Streamlit app, saved models, config-based data switching. | `app/`, `models/` |

### 11.1 Data-mining techniques map

| Task | Technique(s) | Library | Module |
|------|--------------|---------|--------|
| Document type classification | TF-IDF + Multinomial Naive Bayes / Linear SVM / Logistic Regression (compare) | scikit-learn | A |
| Document search & similarity | Vector Space Model, TF-IDF, cosine similarity | scikit-learn | A |
| Keyword extraction | TF-IDF top terms (+ YAKE optional) | scikit-learn | A |
| Student segmentation | K-Means (elbow + silhouette), Agglomerative, DBSCAN; PCA for visualization | scikit-learn | B |
| Course outcome associations | Apriori & FP-Growth (compare runtime) | mlxtend | B |
| Course-taking sequences | PrefixSpan (sequential patterns) | prefixspan | B |
| At-risk prediction | Decision Tree, Random Forest, Gradient Boosting; class imbalance via class weights/SMOTE | scikit-learn, imbalanced-learn | B |
| Survey sentiment | Lexicon-based scoring (AR/EN) + Naive Bayes on labeled synthetic comments | custom / scikit-learn | B |
| Grade prediction | Baselines (course mean, student mean), KNN collaborative filtering, Random Forest / Gradient Boosting regressor | scikit-learn | C |
| Plan optimization | Constraint filtering + 0/1 knapsack (dynamic programming) / exhaustive search over small sets | custom | C |

## 12. Module A — Electronic Quality Archive

**Pipeline**
```
Upload → text extraction (pypdf / python-docx) → cleaning (lowercase, Arabic normalization:
أ/إ/آ→ا, ة→ه, ى→ي, remove diacritics & tatweel; stop-words AR+EN) → TF-IDF (1–2 grams)
→ (a) classifier predicts doc_type   (b) vector stored in index for search/similarity
→ metadata form pre-filled with prediction → save to SQLite + file storage
```

**Search ranking:** score = cosine(query_vec, doc_vec), filtered by metadata, optional boost for most recent version.

**Classifier training:** on the synthetic labeled corpus (~600 docs, 7 classes), stratified 5-fold CV; report accuracy, macro-F1, confusion matrix; pick best of NB / SVM / LR.

**Completeness matrix (FR-A8):** expected documents per (course offering) = {course spec, course report, exam paper, survey report}; heatmap of present/missing.

## 13. Module B — Student Performance Analytics

### 13.1 Clustering students
* **Features per student:** CGPA, mean points in math courses, mean points in programming courses, mean points in humanities, fail count, retake count, average load, withdrawal count, credit-hour progress rate.
* Standardize → K-Means for k = 2…8 → choose k via elbow + silhouette → profile each cluster (e.g. "High achievers", "Strong programmers / weak math", "Struggling — repeated failures", "Slow progress").
* Compare with Agglomerative (Ward) and DBSCAN; visualize with PCA 2D.

### 13.2 Association rules on course outcomes
* **Transactions:** one per student; items = `COURSE=LEVEL` where LEVEL ∈ {High (≥3.3), Mid (2.0–3.0), Low (<2.0)}.
* Apriori/FP-Growth with min_support ≈ 0.05, min_confidence ≈ 0.6; filter lift > 1.2.
* Example insight: `{MATH102=Low, CS201=Low} ⇒ {CS311=Low}` (conf 0.72, lift 2.1) → early-warning rule for advisors.

### 13.3 Sequential patterns
* **Sequences:** per student, ordered list of semester itemsets (courses taken per term).
* PrefixSpan with min_support ≈ 0.1 → frequent paths. Split by outcome (CGPA ≥ 3.0 vs. < 2.0) and compare: which orderings are typical of successful students (e.g. taking `CS241` before `IS212` vs. together).

### 13.4 Bottleneck & prerequisite analysis
* For each (prereq → course) pair: Pearson/Spearman correlation of points; fail rate of course given prereq grade bucket.
* Build a directed prerequisite graph (`networkx`) and compute "unlock power" = number of courses transitively dependent on each course → used later by the advisor.

### 13.5 At-risk prediction
* Target: will the student be on probation next semester (CGPA < 2.0)?
* Features: current CGPA, last-term GPA, trend, failed hours, load, cluster ID, conditional-pass count.
* Models: Decision Tree (interpretable), Random Forest, Gradient Boosting; evaluate with recall-focused metrics (missing an at-risk student is costly) — Recall, Precision, F1, ROC-AUC.

### 13.6 Survey analytics
* Mean scores per item/course/instructor; correlation between satisfaction and mean grade; sentiment distribution of comments; word clouds per course.

## 14. Module C — GPA-Improvement Academic Advisor

### 14.1 Step 1 — Eligibility filter (rules engine, deterministic)
For student *s* and target term *t*:
1. Allowed credit range `[min_h, max_h]`: 12–18; max 12 if on probation; graduation-semester exception (R-10, R-11, R-15, R-16).
2. Candidate pool = courses in the student's degree plan **not yet passed**, plus:
   * **mandatory retakes** of F grades (R-30) — always included first;
   * **optional improvement retakes** of C-/D+/D courses only if CGPA < 2.0, max 4 overall (R-31);
   * never courses passed with C or above (R-32).
3. Keep only courses **offered in term t** (R-17) and whose **prerequisites are all passed** (R-12). Courses failing only R-13 go to a "needs approval" list.
4. Respect category caps (e.g. once 8 HUM elective hours are done, other HUM electives don't count towards the degree).

### 14.2 Step 2 — Grade prediction
For each candidate course *c*, predict points `p̂(s,c)` and uncertainty σ.

* **Features:** student CGPA, last-term GPA, mean points in same department prefix, mean points in prerequisites of *c*, previous attempt grade (for retakes), course difficulty (historical mean points), course level, cluster ID, current load.
* **Models compared:** (1) course mean baseline, (2) student mean baseline, (3) KNN collaborative filtering on the student × course grade matrix, (4) Random Forest regressor, (5) Gradient Boosting regressor. Best model selected by MAE on a **student-level hold-out** (no leakage across students) and temporal split (train on older terms, test on the latest term).

### 14.3 Step 3 — Expected CGPA of a plan
Let `QP` = current quality points, `H` = current GPA hours.
For a plan *P*:

```
QP' = QP + Σ_{c∈P, new} p̂(c)·h(c) + Σ_{c∈P, retake} (p̂(c) − p_old(c))·h(c)    # replacement policy
H'  = H  + Σ_{c∈P, new} h(c)                                                   # retakes add no new hours
E[CGPA'] = QP' / H'
```
(With `retake_policy: average`, retakes add both points and hours — computed from config.)

**Key insight to explain in the report:** retaking an F worth 3 hours with predicted B (3.0) adds +9 quality points *without adding hours*, which is usually the single most effective GPA lever — the optimizer discovers this automatically.

### 14.4 Step 4 — Optimization
* **Objective:** maximize `E[CGPA']` + λ·progress, where *progress* rewards mandatory courses and courses with high "unlock power" (so the advisor doesn't recommend only easy electives and delay graduation). λ is configurable (default 0.02 per unlocked course).
* **Constraints:** total hours ∈ [min_h, desired_h ≤ max_h]; mandatory F-retakes included; category caps; max 4 improvement retakes.
* **Solver:** 0/1 knapsack via dynamic programming over credit hours (small: ≤ 30 candidates × ≤ 21 hours), returning top-3 plans. Risk-averse option: use `p̂ − 0.5σ` instead of `p̂`.

### 14.5 Step 5 — Explanation
For each recommended course, show: reason tag (Mandatory retake / Improvement retake / Required core / Unlocks N courses / High predicted grade), predicted grade with range, and its marginal CGPA contribution.

### 14.6 Worked example
Student S2022-0147, IS major, 87 GPA hours, CGPA 1.86 (probation → max 12 h), F in MATH102 (3h), C- in IS201 (3h).
| Course | Type | p̂ | ΔQP | ΔH |
|--------|------|----|-----|----|
| MATH102 | Mandatory retake (F) | 2.3 | +6.9 | 0 |
| IS201 | Improvement retake (C-) | 3.0 | +3.9 | 0 |
| IS231 | Required, unlocks 2 | 2.7 | +8.1 | +3 |
| HUM232 | Required | 3.3 | +6.6 | +2 |
Hours registered = 3+3+3+2 = 11 ≤ 12 → E[CGPA'] = (161.8 + 25.5) / (87 + 5) ≈ **2.04** → expected to **exit probation**.

## 15. System Architecture

### 15.1 Layers
1. **Presentation:** Streamlit multipage app (`app/`), one page per module + login.
2. **Service layer:** `edupulse/services/` — `ArchiveService`, `AnalyticsService`, `AdvisorService` (pure Python, testable without UI).
3. **Domain logic:** `edupulse/rules/` (bylaw engine), `edupulse/mining/`, `edupulse/ml/`, `edupulse/nlp/`.
4. **Data access:** `edupulse/data/` — repository interfaces + SQLAlchemy implementation; `DataSource` chosen from config.
5. **Storage:** SQLite DB, `storage/documents/`, `models/*.joblib`.

### 15.2 Repository layout
```
EduPulse QA/
├── app/                      # Streamlit UI
│   ├── Home.py
│   └── pages/ 1_📁_Archive.py · 2_📊_Analytics.py · 3_🎓_Advisor.py · 4_⚙️_Admin.py
├── edupulse/
│   ├── config.py             # loads config.yaml + bylaw.yaml
│   ├── data/                 # models (SQLAlchemy), repositories, importers (xlsx, csv)
│   ├── synth/                # synthetic data generators
│   ├── rules/                # bylaw rules engine, GPA calculator, eligibility
│   ├── features/             # feature engineering
│   ├── mining/               # clustering, association, sequences, graph
│   ├── ml/                   # grade predictor, at-risk classifier, training scripts
│   ├── nlp/                  # text extraction, Arabic normalization, TF-IDF, doc classifier
│   └── services/             # archive, analytics, advisor services
├── config/ config.yaml · bylaw.yaml
├── data/ raw/ (xlsx, pdf) · synthetic/ · real/ (git-ignored)
├── storage/documents/        # uploaded files (git-ignored)
├── models/                   # trained models (.joblib)
├── notebooks/ 01_eda … 08_evaluation
├── tests/                    # pytest: rules, gpa, eligibility, optimizer, importers
├── docs/                     # this documentation, report, slides
├── scripts/ seed_db.py · generate_synthetic.py · train_models.py
├── requirements.txt · README.md · .gitignore
```

## 16. Technology Stack

| Concern | Choice | Why |
|---------|--------|-----|
| Language | Python 3.11 | Standard for data mining. |
| UI | **Streamlit** | Fastest way to build data apps; native charts; team learns it quickly (preferred over Flask/Django for this scope). |
| DB / ORM | SQLite + SQLAlchemy 2 | Zero setup; swap to PostgreSQL by changing the connection URL. |
| Data | pandas, numpy, openpyxl | |
| ML / DM | scikit-learn, mlxtend, prefixspan, imbalanced-learn, networkx | |
| NLP | pypdf, python-docx, scikit-learn TF-IDF, custom Arabic normalizer | |
| Visualization | Plotly, Altair (inside Streamlit) | Interactive charts. |
| Docs generation | reportlab, python-docx | Synthetic PDF/DOCX documents & PDF reports. |
| Auth | streamlit-authenticator / bcrypt | |
| Testing / quality | pytest, ruff, black | |
| Collaboration | Git + GitHub (branches, PRs, issues, project board) | |

## 17. Switching to Real Data Without Code Changes

`config/config.yaml`:
```yaml
data_source: synthetic          # synthetic | real
database_url: sqlite:///data/synthetic/edupulse.db
real:
  database_url: sqlite:///data/real/edupulse_real.db
  import_dir: data/real/import  # CSV files following the documented schema
  pseudonymize: true
  salt_env_var: EDUPULSE_SALT
bylaw_file: config/bylaw.yaml
```

* All code reads data **only** through repository interfaces; no module knows whether data is synthetic.
* A documented **import schema** (CSV columns = Section 9.2) with validation (types, allowed letters, known course codes, rule consistency) and a validation report.
* **Pseudonymization on import:** student IDs replaced by `HMAC-SHA256(salt, real_id)`; names/national IDs dropped; dates generalized to term level.
* Changing the bylaw (e.g. a new bylaw version) = editing `bylaw.yaml` + re-importing the course sheet.

## 18. Privacy, Security & Ethics

* Synthetic-first development; real data only with **written college approval**, stored outside the repo (`data/real/` git-ignored).
* Pseudonymization (above), data minimization, k-anonymity check (k ≥ 5) on dashboard aggregates — groups smaller than 5 students are hidden.
* Role-based access; students see only their own record.
* **Recommendations are advisory** — the human advisor stays in the loop (bylaw Art. 10). Explanations are shown for every recommendation to avoid "black-box" decisions.
* Fairness check: compare model error across gender/intake groups (synthetic) and report it.
* Confidential QA documents: access by role; audit log of downloads.

## 19. Evaluation Plan

| Component | Method | Metrics | Target |
|-----------|--------|---------|--------|
| Document classifier | Stratified 5-fold CV | Accuracy, macro-F1, confusion matrix | ≥ 0.85 / ≥ 0.80 |
| Search | 20 test queries with labeled relevant docs | Precision@5, MRR | P@5 ≥ 0.7 |
| Clustering | Internal validity + planted-profile recovery | Silhouette, Davies-Bouldin, ARI vs. planted groups | Silhouette ≥ 0.35 |
| Association rules | Planted rule recovery | Support, confidence, lift; % planted chains found | ≥ 80% of planted chains |
| Sequential patterns | Qualitative + support | Support, comparison by outcome group | Interpretable top-10 |
| At-risk classifier | Temporal split | Recall, F1, ROC-AUC | Recall ≥ 0.80, AUC ≥ 0.85 |
| Grade predictor | Student-level & temporal hold-out | MAE, RMSE, R²; vs. baselines | MAE ≤ 0.55, ≥ 15% better than baseline |
| Advisor | Back-testing on held-out last term: simulate the recommended plan with the generator's "true" grades vs. the plan the student actually took | Δ CGPA, % rule-valid plans, % students exiting probation | 100% valid; positive mean Δ |
| Rules engine | Unit tests per rule ID | Pass rate | 100% |
| Usability | 5 users (classmates) task test + SUS questionnaire | SUS score, task success | SUS ≥ 70 |

## 20. Risks & Mitigation

| Risk | Impact | Mitigation |
|------|--------|-----------|
| Synthetic data too random → no meaningful patterns | High | Planted-pattern generator (Sec. 10.3) + validation plots. |
| Bylaw ambiguity (retake replacement, summer load) | Medium | Configurable rules; confirm with the college/doctor; documented assumptions. |
| Messy xlsx (inconsistent codes, multi-row prerequisites) | Medium | Dedicated importer with normalization + unit tests + manual review report. |
| Arabic text processing quality | Medium | Simple robust normalization; English templates too; evaluate separately. |
| Team integration problems | High | Shared interfaces defined in week 1, GitHub PRs, weekly integration day. |
| Scope creep | Medium | MoSCoW priorities; "Could" items only after all "Must" items are done. |

## 21. Assumptions & Open Questions

**Assumptions (configurable)**
1. Retake grade **replaces** the old grade in CGPA (`retake_policy: replace`).
2. Max summer load = 6 hours.
3. Minor specialization not handled by the advisor in v1.
4. Students who haven't reached 72 hours follow the common Level-1/Level-2 plan; major assigned by the generator at 72 hours.

**Open questions to confirm with the college / course instructor**
1. Does the F grade stay in the CGPA after a successful retake, or is it replaced?
2. Maximum credit hours in the summer semester?
3. Are there newer bylaw amendments after 2011 that should be used instead?
4. List of QA document types required by the faculty's QA unit (to match the classifier classes).

## 22. Glossary

| Term | Meaning |
|------|---------|
| CGPA | Cumulative Grade Point Average (المعدل التراكمي). |
| Credit hour | Weekly lecture hour (or 2–4 lab hours) for one semester. |
| Probation | Academic observation (المالحظة الأكاديمية) when CGPA < 2.0. |
| Conditional pass | C-, D+, D (مقبول مشروط). |
| NAQAAE | National Authority for Quality Assurance and Accreditation of Education (Egypt). |
| CRISP-DM | Cross-Industry Standard Process for Data Mining. |
| TF-IDF | Term Frequency–Inverse Document Frequency. |
| Support / Confidence / Lift | Association-rule interestingness measures. |
| PrefixSpan | Sequential pattern mining algorithm. |

## 23. References

1. Faculty of Computers & Information, Assiut University — *Internal Bylaw for the Bachelor Degree, Credit-Hour System*, 2011.
2. Han, J., Kamber, M., Pei, J. — *Data Mining: Concepts and Techniques*, 3rd ed., Morgan Kaufmann, 2011.
3. Chapman, P. et al. — *CRISP-DM 1.0: Step-by-step data mining guide*, 2000.
4. Agrawal, R., Srikant, R. — "Fast Algorithms for Mining Association Rules", VLDB 1994.
5. Pei, J. et al. — "PrefixSpan: Mining Sequential Patterns Efficiently by Prefix-Projected Pattern Growth", ICDE 2001.
6. Romero, C., Ventura, S. — "Educational Data Mining and Learning Analytics: An updated survey", WIREs Data Mining Knowl. Discov., 2020.
7. Pedregosa, F. et al. — "Scikit-learn: Machine Learning in Python", JMLR 12, 2011.
8. NAQAAE — *Accreditation Standards for Higher Education Institutions* (Egypt).
