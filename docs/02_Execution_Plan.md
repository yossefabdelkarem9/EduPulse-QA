# 02 — Execution Plan & Team Division

**Version:** 2.0 (lean scope) — 2026-12-10
**Assumption:** 5 members, delivery **Fri 2027-01-15** (4 build weeks + 1 week for polishing, report and demo). See §7 for other team sizes.

---

## 1. Roles

Each member owns one part end-to-end: code + notebook + Streamlit page + report section + their part of the presentation.

| Member | Role | Owns |
|--------|------|------|
| **M1** | Team lead · Data & bylaw | Repo setup, `config.yaml`, xlsx importer, **GPA + bylaw rules** (`bylaw.py`) with tests, `data_loader.py`, integration. |
| **M2** | Synthetic data & EDA | `generate_data.py` (students, grades, surveys), planted patterns (`ground_truth.md`), EDA notebook. |
| **M3** | Quality archive | Synthetic documents, text extraction, TF-IDF search, Naive Bayes type suggestion, survey summary, **Archive page**. |
| **M4** | Pattern mining | K-Means, Apriori, sequential patterns, prerequisite impact, **Analytics page**. |
| **M5** | Advisor & app | `advisor.py` (plan + what-if), timetable term offering, **Advisor page**, app shell (`app.py`, navigation, layout). |

## 2. Timeline

| Week | Dates | Goal | Milestone (Friday demo) |
|------|-------|------|-------------------------|
| **W1** | Dec 12 – 18 | Foundation | Repo + structure; xlsx imported to `courses / requirements / prerequisites.csv`; `bylaw.py` GPA calc tested; **small sample dataset** (100 students) so everyone can start; empty app with 3 pages. |
| **W2** | Dec 19 – 25 | Data + first results | Full synthetic dataset (~2,000 students) passing bylaw checks; EDA notebook; first versions of search, clustering and term offering in notebooks. |
| **W3** | Dec 26 – Jan 1 | Core features | Archive page working; Apriori + sequences done; eligibility rules + expected-CGPA in advisor; Analytics page started. |
| **W4** | Jan 2 – 8 | Feature complete | All three pages complete on full data; evaluation numbers (§14 of doc 01) computed; real-data switch tested with a small dummy CSV folder. |
| **W5** | Jan 9 – 15 | Finish | Bug fixing, UI polish, report, slides, demo rehearsal. **Final delivery.** |

## 3. Tasks per Member

### M1 — Team lead · Data & bylaw
| Week | Task | Done when |
|------|------|-----------|
| W1 | Create repo, folders (doc 01 §15), `requirements.txt`, `.gitignore`, `config.yaml`. | Everyone can clone and run `streamlit run app.py`. |
| W1 | `import_bylaw.py`: read the 9 sheets of `كلية.xlsx`, clean codes (`CS 141` → `CS141`), handle multi-row prerequisites, write 3 CSVs. | CSVs reviewed; course count and credit totals per category match the bylaw (18/28/42/42/14 = 144). |
| W1 | `bylaw.py`: grade table, points, term GPA, CGPA (with retake replacement), level, standing, probation. | Unit tests pass, including hand-calculated cases. |
| W2 | `bylaw.py`: allowed load, prerequisite check, retake options, remaining requirements. | One test per rule (R-10, R-12, R-15, R-17, R-30, R-31, R-32). |
| W2 | `data_loader.py`: load all CSVs from `config.yaml` folder, with column checks. | Other modules use only `data_loader`. |
| W3–W4 | Code review, merge, weekly integration; dummy `data/real/` folder test. | Switching `data_dir` works without code change. |
| W5 | Report editor: merge sections, intro, bylaw & data design, conclusion. | Report complete. |

### M2 — Synthetic data & EDA
| Week | Task | Done when |
|------|------|-----------|
| W1 | Design the generator + list of planted patterns (`ground_truth.md`); deliver the small sample dataset. | M4 and M5 can start working. |
| W2 | `generate_data.py`: students (ability, aptitudes), grade formula, semester-by-semester registration using `bylaw.py`, major choice at 72 h, surveys. | ~2,000 students (incl. a new first-year cohort), all records pass bylaw checks, seed 42. |
| W2–W3 | `01_eda.ipynb`: grade distribution, fail rate per course, CGPA by major/cohort, correlations. | Realistic numbers (mean ≈ 2.6–2.8 points, fail rate 8–15%). |
| W3–W4 | Help M4 with the KPI section of the Analytics page; help M5 with model features. | KPIs visible in app. |
| W5 | Report: synthetic data + EDA sections; usability check of all pages. | Sections done. |

### M3 — Quality archive
| Week | Task | Done when |
|------|------|-----------|
| W1 | Document templates (course spec, course report, exam, survey report, meeting minutes). | Templates reviewed. |
| W2 | Generate ~100 documents + `documents.csv`; text extraction (PDF/DOCX/TXT) + Arabic/English cleaning. | Upload of a real PDF extracts text correctly. |
| W2–W3 | TF-IDF search + similar documents; Naive Bayes type suggestion (`04_archive.ipynb`: accuracy, confusion matrix, Hit@5 on 15 queries). | Metrics recorded. |
| W3–W4 | **Archive page**: upload form (with suggested type), search + filters, results, view/download, similar docs, survey summary per course. | Full flow works in the app. |
| W5 | Report: archive section; slides. | Done. |

### M4 — Pattern mining
| Week | Task | Done when |
|------|------|-----------|
| W1–W2 | Student feature table; K-Means (elbow + silhouette, PCA chart, cluster names) in `02_mining.ipynb`. | Clusters match planted groups. |
| W3 | Apriori on course outcomes (Low/Mid/High); sequential patterns (high vs. low CGPA); prerequisite impact table. | Planted rules recovered; top rules/sequences interpreted. |
| W3–W4 | **Analytics page**: KPIs + filters, difficult courses, clusters, rules table, sequences, prerequisite impact. | Page complete on full data. |
| W5 | Report: clustering, association rules, sequences sections; slides. | Done. |

### M5 — Advisor & app
| Week | Task | Done when |
|------|------|-----------|
| W1 | App shell: `app.py`, sidebar navigation, page layout, shared chart/table helpers. | 3 empty pages with the final look. |
| W2 | Read the official timetables and assign each course its term (Fall / Spring / both); check that prerequisite chains are finishable in 8 terms. | Term offering reviewed. |
| W3 | `advisor.py`: eligible courses (uses `bylaw.py`), expected CGPA, greedy plan selection, reasons. | Unit tests: plans never break a rule; worked example in doc 01 reproduced. |
| W4 | **Advisor page**: student selector, profile + transcript, remaining requirements, hours slider, recommended plan with reasons, current → expected CGPA. | Recommendation in < 2 s. |
| W4 | Advisor evaluation: expected CGPA of recommended vs. naive plan for all students. | Numbers in the notebook. |
| W5 | Report: advisor section; demo script and live demo. | Done. |

## 4. Interfaces (agreed in W1)

```python
# src/data_loader.py  (M1)
load_courses(), load_requirements(), load_prerequisites(), load_students(),
load_enrollments(), load_surveys(), load_documents()          # -> pandas.DataFrame

# src/bylaw.py  (M1)
compute_cgpa(enrollments) -> float
student_status(student_id) -> dict      # level, passed_hours, cgpa, probation, standing
allowed_hours(student_id) -> (min, max)
eligible_courses(student_id, term) -> DataFrame   # course, kind: new | mandatory_retake | improvement_retake

# src/advisor.py  (M5)
cgpa_effect(state, rows) -> float                             # rows: kind, credit_hours, target, prev_points

# src/archive.py  (M3)
search(query, filters, k=10) -> DataFrame
suggest_type(text) -> str
```

## 5. Workflow

* **GitHub:** `main` always runs; one branch per task (`m3-search`); merge through a pull request reviewed by one teammate.
* **Board:** GitHub Projects with columns *To do → In progress → Review → Done*.
* **Meetings:** short online check-in Saturday & Wednesday; **Friday** milestone demo (30 min).
* **Rule:** no bylaw number written in code — always read from `config.yaml`.

**Definition of Done:** merged via reviewed PR · works on the full dataset · tests pass (for rules/advisor logic) · notebook re-runs from top to bottom · short write-up added to the report draft.

## 6. Final Deliverables

| Deliverable | Owner |
|-------------|-------|
| Working Streamlit app + source code + README (how to run) | M1, M5 |
| 4 notebooks with results (EDA, mining, advisor, archive) | M2, M4, M5, M3 |
| Report (~20–25 pages): introduction, bylaw & data, methodology (CRISP-DM), each module, evaluation, conclusion | M1 editor, all write |
| Presentation (~12 slides) + live demo | All |

## 7. Other Team Sizes

| Team | Change |
|------|--------|
| 4 | M1 also builds the synthetic generator; M4 takes the EDA notebook. |
| 3 | M1 = data + bylaw + generator; M2 = archive + analytics; M3 = advisor + app. |
| 6 | M6 owns the UI (app shell, styling, all pages' polish) and the demo; M5 focuses on model + advisor. |
