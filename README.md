# EduPulse QA

**Smart Quality Assurance Automation & Academic Advising System**
Data Mining final project — Faculty of Computers & Information, Assiut University.

| Module | What it does | Data-mining techniques |
|--------|--------------|------------------------|
| 📁 **Quality Archive** | Store, search and retrieve QA documents; suggest the document type; course-survey summaries. | TF-IDF + cosine similarity, Multinomial Naive Bayes |
| 📊 **Performance Analytics** | Student groups, relations between course outcomes, course-taking sequences of strong vs. weak students, prerequisite impact. | K-Means (+ PCA), Apriori, PrefixSpan *(both implemented from scratch)* |
| ➕ **Add Student** | Enter a student who is not in the data (profile + every course and grade); see the advisor plan and the best-case CGPA; optionally save to the data. | Same rules engine |
| 🗂️ **Data Schema** | The ERD and the columns of every table. | — |
| 🎓 **Academic Advisor** | For a chosen student and number of credit hours, recommends the courses offered next term that the bylaw allows and that raise the CGPA the most. Every course starts at a target grade (default B) that the student can change to see the effect (what-if). | Bylaw rules engine + timetable term offering + CGPA arithmetic |

## Run

```bash
pip install -r requirements.txt
streamlit run app.py
```

Or use `run.sh` (Linux/macOS) / `run.bat` (Windows), which also create the virtual environment
on first run. If `data/synthetic/` is empty, the app generates the synthetic data itself on
the first start (≈ 20 s).

Other commands:

```bash
python -m src.import_bylaw          # كلية.xlsx -> courses / requirements / prerequisites CSV
python -m src.generate_data         # regenerate synthetic students, grades, surveys, documents
python -m pytest                    # 33 unit tests (bylaw rules + advisor arithmetic)
```

## Switching to real data (no code changes)

1. Put real, anonymized CSV files in `data/real/` with the same columns as `data/synthetic/`
   (`students`, `enrollments`, `surveys`, `documents`; the course catalog can be re-imported
   with `import_bylaw`).
2. In `config.yaml` set `data.dir: data/real`.

Only `src/data_loader.py` reads files, so nothing else changes. All bylaw numbers (grade
scale, load limits, probation, retake rules) are also in `config.yaml`.

## Project structure

```
app.py                 Streamlit entry point (navigation)
views/                 home · archive · analytics · advisor · add student · schema pages
src/
  config.py            loads config.yaml
  data_loader.py       the only module that reads (and appends) data
  schema.py            tables, columns, keys and relations (ERD) — single source of truth
  advisor_panel.py     per-student plan / progress / transcript panel (advisor + add student)
  import_bylaw.py      parses the bylaw workbook + timetables (with a correction report)
  bylaw.py             rules engine: grades, CGPA, standing, eligibility (R-xx rules)
  generate_data.py     synthetic students/grades/surveys with planted patterns
  synthetic_documents.py  synthetic QA documents
  archive.py           TF-IDF search, Naive Bayes, text extraction (PDF/DOCX/TXT)
  mining.py            K-Means, Apriori, PrefixSpan, difficulty, prerequisite impact
  advisor.py           eligible courses -> target grades -> expected CGPA -> plan
  ui.py                shared Streamlit helpers and chart style
config.yaml            data folder + bylaw rules
data/raw/              لائحة أسيوط.pdf, كلية.xlsx, student timetables (Fall / Spring)
data/synthetic/        generated CSVs + documents/ + import_report.txt
tests/                 pytest unit tests
docs/                  documentation, execution plan, bylaw rules reference
```

## Documentation

* [docs/01_Project_Documentation.md](docs/01_Project_Documentation.md) — objectives, requirements, data design, methodology, modules, evaluation
* [docs/02_Execution_Plan.md](docs/02_Execution_Plan.md) — team roles, timeline, tasks
* [docs/03_Bylaw_Rules_Reference.md](docs/03_Bylaw_Rules_Reference.md) — every enforced rule with its bylaw article
* [docs/04_Data_Schema_ERD.md](docs/04_Data_Schema_ERD.md) — ERD and the columns of every table (what real data must look like).
