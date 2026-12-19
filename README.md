# EduPulse QA

Smart Quality Assurance & Academic Advising System — Data Mining final project,
Faculty of Computers & Information, Assiut University.

- **Overview** — data schema (ERD), data explorer and the data-cleaning report.
- **Quality Archive** — store, search (TF-IDF + cosine similarity) and classify (Naive Bayes) QA documents; survey summaries.
- **Performance Analytics** — interactive charts, K-Means clustering, Apriori association rules,
  course-taking sequences, and early-warning models (classification + regression, single models vs ensembles).
- **Student Record** — the student's path term by term: grades, term GPA and CGPA after each term.
- **Academic Advisor** — the most important courses first (failed, mandatory, courses that unlock others),
  within credit hours, prerequisites, bylaw rules and the term timetable (First term / Second term from `config.yaml`;
  summer up to 9 h only for students behind; years 1-2 general, the major from year 3; never a course of a
  later year, from year 3 an elective at most one early), with a
  reason for each course, graduation progress, the road to graduation, and the predicted risk and next-term GPA.

```bash
pip install -r requirements.txt
streamlit run app.py
```

`python -m src.generate_data` rebuilds the synthetic data · `python -m src.scenario` checks the
normal-student path in `data/bylaw/normal_path.csv` (18 h × 8 terms) · `python -m pytest` runs the tests ·
set `data_dir` in `config.yaml` to use real anonymized data.

Full explanation: [docs/Documentation.md](docs/Documentation.md) · Team tasks: [docs/Team_Tasks.md](docs/Team_Tasks.md) · Leader guide: [docs/Leader_Guide.md](docs/Leader_Guide.md) · How it all works: [docs/How_It_Works.md](docs/How_It_Works.md)
