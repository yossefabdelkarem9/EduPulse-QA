# EduPulse QA

Smart Quality Assurance & Academic Advising System — Data Mining final project,
Faculty of Computers & Information, Assiut University.

- **Quality Archive** — store, search (TF-IDF + cosine similarity) and classify (Naive Bayes) QA documents; survey summaries.
- **Performance Analytics** — K-Means clustering, Apriori association rules, course-taking sequences.
- **Academic Advisor** — courses that raise the CGPA within credit hours, prerequisites and bylaw rules.

```bash
pip install -r requirements.txt
streamlit run app.py
```

`python -m src.generate_data` rebuilds the synthetic data · `python -m pytest` runs the tests ·
set `data_dir` in `config.yaml` to use real anonymized data.

Full explanation: [docs/Documentation.md](docs/Documentation.md) · Team tasks: [docs/Team_Tasks.md](docs/Team_Tasks.md)
