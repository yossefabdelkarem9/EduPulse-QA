# 02 — Execution Plan & Team Division

**Project:** EduPulse QA — Smart QA Automation & Academic Advising System
**Version:** 1.0 — 2026-12-10
**Assumptions:** team of **5 members**, **5 weeks** (Sat 2026-12-12 → Fri 2027-01-15), ~12–15 hours per member per week.
*(If team size or deadline differ, see [§9 Adjusting the plan](#9-adjusting-the-plan).)*

---

## 1. Team Roles

Each member **owns** one area end-to-end (code + notebook + tests + report chapter + demo part). Ownership ≠ working alone: every PR is reviewed by one other member.

| # | Role | Owns | Main skills used |
|---|------|------|------------------|
| **M1** | **Team Lead & Data Engineer** | Repo setup, DB schema, xlsx/PDF importers, `bylaw.yaml`, **rules engine + GPA calculator**, real-data import & pseudonymization, integration. | Python, SQL, testing |
| **M2** | **Synthetic Data & EDA Engineer** | Synthetic generator (students, grades, surveys), data validation plots, EDA notebook, at-risk classifier. | pandas, statistics, classification |
| **M3** | **QA Archive / NLP Engineer** | Module A: document generator, text extraction, Arabic normalization, TF-IDF search, document classifier, similarity, completeness matrix. | NLP, classification |
| **M4** | **Pattern Mining Analyst** | Module B mining: clustering, association rules, sequential patterns, prerequisite graph & bottlenecks, survey analytics. | Clustering, Apriori/FP-Growth, PrefixSpan |
| **M5** | **ML & Advisor Engineer + UI Lead** | Module C: grade predictor, plan optimizer, explanations; Streamlit app shell, navigation, theme, auth. | Regression, optimization, Streamlit |

Shared by everyone: Streamlit page for their own module (inside M5's shell), unit tests, report chapter, slides for their part.

**Report & presentation owners:** M1 = editor-in-chief (merges chapters, formatting, references); M5 = demo script & video.

## 2. Work Breakdown Structure (WBS)

```
EduPulse QA
├── 1. Foundation (M1)            1.1 repo & CI  1.2 schema  1.3 xlsx importer  1.4 bylaw.yaml  1.5 rules engine  1.6 GPA calc
├── 2. Data (M2)                  2.1 student model  2.2 grade model  2.3 registration sim  2.4 surveys  2.5 validation  2.6 EDA
├── 3. Archive (M3)               3.1 doc generator  3.2 extraction  3.3 AR normalizer  3.4 TF-IDF index  3.5 classifier  3.6 UI
├── 4. Analytics (M4)             4.1 features  4.2 clustering  4.3 assoc. rules  4.4 sequences  4.5 graph  4.6 surveys  4.7 UI
├── 5. Advisor (M5)               5.1 features  5.2 grade predictor  5.3 eligibility (uses 1.5)  5.4 optimizer  5.5 explain  5.6 UI
├── 6. Integration & QA (M1+all)  6.1 app shell/auth  6.2 integration  6.3 tests  6.4 performance  6.5 usability test
└── 7. Deliverables (all)         7.1 report  7.2 slides  7.3 demo video  7.4 README/install guide
```

## 3. Timeline (5 sprints × 1 week)

```
Week               W1 (Dec 12-18)  W2 (Dec 19-25)  W3 (Dec 26-Jan 1)  W4 (Jan 2-8)   W5 (Jan 9-15)
Foundation   M1    ██████████      ████ rules       ░░ support          ██ real-data   ██ integration
Synthetic    M2    ████ design     ██████████       ████ validate/EDA   ████ at-risk   ░░
Archive      M3    ████ templates  ██████████       ██████████ UI       ████ eval      ░░
Mining       M4    ████ features*  ████ clustering  ██████████ rules/seq ████ UI       ░░
Advisor/UI   M5    ████ app shell  ████ features*   ██████████ predictor██████ optim.  ██ polish
Report/Demo  All                                                         ████ chapters  ██████ final
Milestones         ▲M1             ▲M2              ▲M3                 ▲M4            ▲M5
```
\* M4/M5 start on a small "mini dataset" from M2 until the full generator is ready (decouples the team).

### Milestones (each = demo to the whole team on Friday)

| ID | Date | Milestone | Exit criteria |
|----|------|-----------|---------------|
| **M1** | Fri Dec 18 | **Foundation ready** | Repo + structure; DB schema; all 9 xlsx sheets imported into `courses / course_requirements / prerequisites`; `bylaw.yaml`; app shell runs with empty pages; interfaces agreed (§5). |
| **M2** | Fri Dec 25 | **Data ready** | Full synthetic DB (~2,100 students, 7 cohorts) passing rule validation; GPA calculator + rules engine with tests; 600 synthetic documents generated. |
| **M3** | Fri Jan 1 | **Models v1** | Doc classifier + search working; clustering, association rules, sequences in notebooks; grade predictor v1 vs. baselines. |
| **M4** | Fri Jan 8 | **Feature complete** | All "Must" requirements visible in the app; optimizer + explanations; evaluation notebook; real-data import path tested with a dummy CSV. |
| **M5** | Fri Jan 15 | **Release** | Bugs fixed, usability test done, report + slides + demo video finished, tagged `v1.0`. |

## 4. Detailed Task List per Member

Format: `ID — task — output — est. hours — depends on`.

### M1 — Team Lead & Data Engineer

| ID | Task | Output | Est. | Dep. |
|----|------|--------|-----:|------|
| T1.1 | Create GitHub repo, folder structure (doc 01 §15.2), `.gitignore`, `requirements.txt`, ruff/black, pytest, GitHub Actions CI. | Repo | 4 | — |
| T1.2 | SQLAlchemy models for all tables (doc 01 §9.2) + `init_db`. | `edupulse/data/models.py` | 5 | T1.1 |
| T1.3 | **xlsx importer**: parse 9 sheets, normalize codes (`CS 141`→`CS141`), handle multi-row prerequisites, per-major R/E status, terms; produce import report of anomalies. | `edupulse/data/importers/bylaw_xlsx.py` + tests | 8 | T1.2 |
| T1.4 | `config/bylaw.yaml` with every R-xx value (grade table, loads, thresholds, retake policy). | YAML | 2 | — |
| T1.5 | **GPA calculator** (term GPA, CGPA, standing, honors) supporting `replace`/`average` retake policies. | `edupulse/rules/gpa.py` + tests | 5 | T1.4 |
| T1.6 | **Rules engine**: `allowed_load()`, `is_eligible()`, `remaining_requirements()`, `retake_options()`, `level_of()`, `probation_status()`; ≥ 1 test per R-ID. | `edupulse/rules/` + tests | 12 | T1.3, T1.5 |
| T1.7 | Repository interfaces + SQL implementation; `DataSource` from config. | `edupulse/data/repositories.py` | 5 | T1.2 |
| T1.8 | Real-data CSV importer with validation + HMAC pseudonymization; dummy real CSV for test. | `importers/real_csv.py` | 6 | T1.7 |
| T1.9 | Admin page (users, data source info, re-seed). | `app/pages/4_Admin.py` | 4 | T6.1 |
| T1.10 | Weekly integration, code review, release tagging; report chapters: Introduction, Bylaw analysis, Data design, Architecture. | Report ch. 1, 3, 4 | 12 | — |

### M2 — Synthetic Data & EDA Engineer

| ID | Task | Output | Est. | Dep. |
|----|------|--------|-----:|------|
| T2.1 | Design doc for generator: latent variables, distributions, planted patterns list (ground truth file). | `docs/synthetic_design.md`, `data/synthetic/ground_truth.json` | 4 | — |
| T2.2 | **Mini dataset** (200 students, simple) delivered Day 4 of W1 so M4/M5 can start. | `data/synthetic/mini.db` | 3 | T1.2 |
| T2.3 | Student & course latent models (ability, aptitudes, difficulty, skill profile). | `edupulse/synth/population.py` | 5 | T2.1 |
| T2.4 | Grade model incl. prerequisite & overload effects; mark → letter via bylaw table. | `edupulse/synth/grades.py` | 5 | T1.4 |
| T2.5 | Semester-by-semester registration simulation using M1's rules engine (probation, retakes, W/IC, summer, major choice at 72 h, graduation/dismissal). | `edupulse/synth/simulate.py` | 12 | T1.6 |
| T2.6 | Survey generator (Likert + AR/EN comments, sentiment labels). | `edupulse/synth/surveys.py` | 4 | T2.5 |
| T2.7 | Validation: distributions, fail rates, rule-compliance check, plots. | `notebooks/01_eda.ipynb` | 5 | T2.5 |
| T2.8 | **At-risk classifier** (DT/RF/GB, imbalance handling, temporal split) + dashboard widget. | `edupulse/ml/at_risk.py`, notebook 06 | 8 | T2.5 |
| T2.9 | `scripts/generate_synthetic.py --seed 42 --students 2100`. | Script | 2 | T2.6 |
| T2.10 | Report chapters: Synthetic data generation, EDA, At-risk prediction. | Report ch. 5, 6 (part) | 8 | — |

### M3 — QA Archive / NLP Engineer

| ID | Task | Output | Est. | Dep. |
|----|------|--------|-----:|------|
| T3.1 | Extract course descriptions from the bylaw PDF (pages 14+) into `data/raw/course_descriptions.json`. | JSON | 4 | — |
| T3.2 | Document templates for 7 types; generator → ~600 PDF/DOCX with labels (course reports use real stats from synthetic grades). | `edupulse/synth/documents.py` | 10 | T3.1, T2.5 |
| T3.3 | Text extraction (pypdf, python-docx) + Arabic/English normalization + stop-words. | `edupulse/nlp/extract.py`, `normalize.py` + tests | 6 | — |
| T3.4 | TF-IDF index, search (cosine + filters), similar docs, keywords; persisted vectorizer. | `edupulse/nlp/index.py` | 6 | T3.3 |
| T3.5 | Doc-type classifier: NB vs. LinearSVC vs. LR, 5-fold CV, confusion matrix; save best. | `edupulse/ml/doc_classifier.py`, notebook 03 | 6 | T3.2 |
| T3.6 | `ArchiveService` (upload, version, duplicate check, completeness matrix). | `edupulse/services/archive.py` | 6 | T1.7, T3.4 |
| T3.7 | **Archive page**: upload form with predicted type, search bar + filters, results, preview, download, similar docs, completeness heatmap. | `app/pages/1_Archive.py` | 10 | T6.1 |
| T3.8 | Search evaluation: 20 queries, P@5, MRR. | notebook 03 | 3 | T3.4 |
| T3.9 | Report chapter: Quality Archive (text mining). | Report ch. 7 | 6 | — |

### M4 — Pattern Mining Analyst

| ID | Task | Output | Est. | Dep. |
|----|------|--------|-----:|------|
| T4.1 | Student feature table (CGPA, per-area means, fails, retakes, load, progress rate). | `edupulse/features/student.py` | 4 | T2.2 |
| T4.2 | Clustering: K-Means (elbow, silhouette), Agglomerative, DBSCAN; PCA plot; cluster profiling & naming; ARI vs. ground truth. | `edupulse/mining/clustering.py`, notebook 04 | 8 | T4.1 |
| T4.3 | Transactions (`COURSE=High/Mid/Low`) + Apriori vs. FP-Growth (runtime comparison), rule filtering, planted-rule recovery. | `edupulse/mining/association.py`, notebook 05 | 8 | T2.5 |
| T4.4 | Sequences per student + PrefixSpan; compare high vs. low CGPA groups. | `edupulse/mining/sequences.py`, notebook 05 | 7 | T2.5 |
| T4.5 | Prerequisite graph (networkx): unlock power, bottlenecks, prereq-grade correlation. *(Unlock power is consumed by M5's optimizer.)* | `edupulse/mining/prereq_graph.py` | 5 | T1.3 |
| T4.6 | Survey analytics: item means, satisfaction vs. grades, lexicon sentiment, word cloud. | `edupulse/mining/surveys.py` | 5 | T2.6 |
| T4.7 | `AnalyticsService` + **Analytics page** (KPIs, filters, difficult courses, clusters, rules table/network, sequences, surveys, at-risk list from M2). | `services/analytics.py`, `app/pages/2_Analytics.py` | 12 | T6.1 |
| T4.8 | Report chapters: Clustering, Association & Sequential patterns, Survey analysis. | Report ch. 8 | 8 | — |

### M5 — ML & Advisor Engineer + UI Lead

| ID | Task | Output | Est. | Dep. |
|----|------|--------|-----:|------|
| T6.1 | **App shell**: Streamlit multipage, theme, sidebar, login/roles, shared components (KPI card, table, chart helpers). Delivered end of W1. | `app/Home.py`, `app/components/` | 8 | T1.1 |
| T5.1 | Student × course feature builder for prediction (no leakage: only info before the term). | `edupulse/features/student_course.py` | 6 | T2.2 |
| T5.2 | Grade predictor: course-mean & student-mean baselines, KNN-CF, RF, GBR; student-level + temporal split; MAE/RMSE/R²; uncertainty via RF tree variance/quantiles. | `edupulse/ml/grade_predictor.py`, notebook 07 | 12 | T5.1 |
| T5.3 | Plan optimizer: candidate set from rules engine, expected-CGPA formula (config retake policy), knapsack DP, top-3 plans, risk-averse mode, progress term with unlock power. | `edupulse/advisor/optimizer.py` + tests | 10 | T1.6, T4.5 |
| T5.4 | Explanation generator (reason tags, marginal ΔCGPA). | `edupulse/advisor/explain.py` | 4 | T5.3 |
| T5.5 | `AdvisorService` + **Advisor page**: profile, transcript, requirements progress bars, desired-hours slider, plan table with explanations, alternatives, needs-approval list, what-if simulator. | `services/advisor.py`, `app/pages/3_Advisor.py` | 12 | T6.1, T5.4 |
| T5.6 | Advisor back-testing evaluation (recommended vs. actual plan on last term). | notebook 08 | 5 | T5.3 |
| T5.7 | Demo script + 5-min demo video; report chapters: Grade prediction, Advisor. | Video, report ch. 9 | 8 | — |

### Shared (all members, W5)

| ID | Task | Owner | Est. |
|----|------|-------|-----:|
| T7.1 | Usability test with 5 classmates + SUS questionnaire. | M5 leads, all help | 2 each |
| T7.2 | Bug bash day (everyone tests others' pages). | All | 3 each |
| T7.3 | Report: Evaluation, Ethics & privacy, Conclusion & future work. | M1 + all | 2 each |
| T7.4 | Slides (12–15 slides, ~2 per member) + rehearsal. | All | 3 each |

**Load check (approx.):** M1 ≈ 63 h, M2 ≈ 56 h, M3 ≈ 57 h, M4 ≈ 57 h, M5 ≈ 65 h (+ ~10 h shared each) → ~13–15 h/week each.

## 5. Interfaces Agreed in Week 1 (contracts between members)

These signatures let everyone work in parallel. They are frozen at milestone M1; changes need a PR approved by the owner and M1.

```python
# edupulse/rules (M1)
def compute_cgpa(enrollments: pd.DataFrame, policy: str = cfg.retake_policy) -> GPAResult
def allowed_load(student: StudentState, term: Term) -> tuple[int, int]        # (min, max)
def remaining_requirements(student: StudentState) -> RequirementsReport
def eligible_courses(student: StudentState, term: Term) -> EligibilityResult  # .eligible, .needs_approval, .mandatory_retakes, .improvement_retakes

# edupulse/ml (M5 / M2)
class GradePredictor:  def predict(self, student_id: str, courses: list[str]) -> pd.DataFrame  # course, p_hat, p_low, p_high
class AtRiskModel:     def score(self, student_ids: list[str]) -> pd.DataFrame                # student_id, risk

# edupulse/mining (M4)
def unlock_power(course_code: str, major: str) -> int
def cluster_of(student_id: str) -> int

# edupulse/nlp (M3)
class DocumentIndex:   def search(self, query: str, filters: dict, k: int = 10) -> list[SearchHit]
class DocClassifier:   def predict(self, text: str) -> tuple[str, float]

# edupulse/data (M1) — the ONLY way to read/write data
class StudentRepository / CourseRepository / EnrollmentRepository / DocumentRepository / SurveyRepository
```

## 6. Collaboration Workflow

* **Git:** `main` (protected, always runs) ← `dev` ← feature branches `feat/<member>-<task-id>` (e.g. `feat/m3-T3.4-search`).
* **PR rules:** ≥ 1 reviewer, CI green (ruff + pytest), no notebook outputs > 5 MB, no data files except `data/raw`.
* **Commits:** Conventional style (`feat:`, `fix:`, `docs:`, `test:`), referencing task IDs.
* **Board:** GitHub Projects — columns *Backlog → This sprint → In progress → Review → Done*; one card per task ID above.
* **Meetings:** 15-min stand-up (online) Sat/Mon/Wed; **Friday**: milestone demo + integration + plan next sprint (45 min).
* **Communication:** one group chat for quick questions; decisions recorded in `docs/decisions.md` (date, decision, reason).

## 7. Definition of Done (for every task)

1. Code merged to `dev` through a reviewed PR, CI green.
2. Unit tests for logic (rules, GPA, optimizer, importers, normalizer) — not required for pure UI.
3. Docstrings + type hints; no hard-coded bylaw numbers (must come from `bylaw.yaml`).
4. Works on the **full synthetic DB**, not only on the mini dataset.
5. Notebook (if any) re-runs top-to-bottom with seed 42.
6. Short note added to the owner's report chapter draft (what, how, results, figure).

## 8. Final Deliverables Checklist

| # | Deliverable | Owner | Due |
|---|-------------|-------|-----|
| D1 | Source code repository, tagged `v1.0`, with README & install guide | M1 | Jan 15 |
| D2 | Running Streamlit app (local + optional Streamlit Community Cloud with synthetic data) | M5 | Jan 15 |
| D3 | Project report (≈ 35–45 pages, IEEE-style references) — chapters below | M1 (editor) | Jan 14 |
| D4 | Notebooks 01–08 with results | each owner | Jan 12 |
| D5 | Presentation slides (12–15) | All | Jan 14 |
| D6 | Demo video (5 min) | M5 | Jan 14 |
| D7 | This documentation set (`docs/01–03`) updated to final | M1 | Jan 15 |

**Report outline:** 1 Introduction · 2 Related work (EDM, course recommenders, document mining) · 3 Bylaw analysis · 4 System design & architecture · 5 Synthetic data · 6 EDA & preprocessing · 7 Quality archive (text mining) · 8 Pattern mining (clustering, association, sequential, surveys) · 9 Grade prediction & GPA advisor · 10 Evaluation · 11 Privacy & ethics · 12 Conclusion & future work · References · Appendices (data dictionary, rules table, user guide).

## 9. Adjusting the Plan

| If the team has… | Change |
|------------------|--------|
| **4 members** | Merge M2 into M1+M4: M1 takes the generator (T2.1–T2.7, grows to ~4 weeks of core work), M4 takes the at-risk classifier (T2.8). |
| **6 members** | Split M5: new **M6 = UI/UX & Integration** takes T6.1, T7.1, all page polishing and the demo; M5 focuses on predictor + optimizer. |
| **3 members** | M1 = Foundation + Synthetic data; M2 = Archive + Survey analytics; M3 = Mining + Advisor + UI shell. Drop "Should/Could" items (FR-A7, A10, B8, C-9, C-10). |
| **Less time (3 weeks)** | Merge W1+W2 (use the mini dataset longer), keep only **Must** requirements, one model per task instead of comparisons (but keep ≥ 1 baseline). |
| **More time** | Add minor-specialization planning, multi-semester roadmap to graduation, PostgreSQL + Docker deployment. |

## 10. Risk Watchlist for the Lead (check every Friday)

* Is the mini dataset → full dataset switch done by **Dec 25**? (Everything after depends on it.)
* Are rules-engine tests 100% green? (Advisor correctness depends on it.)
* Is every member's page visible in the app by **Jan 8**?
* Is the report draft ≥ 60% by **Jan 10**?
