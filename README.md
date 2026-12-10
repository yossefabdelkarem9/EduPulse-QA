# EduPulse QA

**Smart Quality Assurance Automation & Academic Advising System**
Data Mining final project — Faculty of Computers & Information, Assiut University.

EduPulse QA is a Streamlit web app with three modules:

| Module | What it does | Main data-mining techniques |
|--------|--------------|-----------------------------|
| 📁 **Quality Archive** | Store, search and auto-classify QA documents (course specs, reports, exams, surveys, minutes). | TF-IDF, cosine similarity, Naive Bayes / SVM text classification |
| 📊 **Analytics Dashboard** | Discover patterns in student performance and course-taking sequences. | K-Means clustering, Apriori / FP-Growth, PrefixSpan, at-risk classification |
| 🎓 **Academic Advisor** | Recommend the bylaw-compliant course plan that maximizes expected CGPA. | Grade prediction (RF / GBR / KNN-CF) + constraint-based knapsack optimization |

The app runs on **synthetic data** built from the real Assiut FCI bylaw (144 credit hours, 4 majors, real course codes and prerequisites), and switches to **real anonymized data** by editing `config/config.yaml` only.

## Documentation

| File | Contents |
|------|----------|
| [docs/01_Project_Documentation.md](docs/01_Project_Documentation.md) | Proposal + SRS: objectives, requirements, data design, synthetic data, CRISP-DM methodology, algorithms, architecture, evaluation, privacy. |
| [docs/02_Execution_Plan.md](docs/02_Execution_Plan.md) | Team roles, WBS, 5-week timeline, task list per member, interfaces, workflow, Definition of Done. |
| [docs/03_Bylaw_Rules_Reference.md](docs/03_Bylaw_Rules_Reference.md) | Every bylaw rule the system enforces (R-01 … R-34) with article references. |

## Source material

* `لائحة أسيوط.pdf` — internal bylaw (credit-hour system, 2011).
* `كلية.xlsx` — courses per category & major, credit hours, prerequisites, grade table.

*(These move to `data/raw/` once the repository structure is created in task T1.1.)*

## Quick start *(available after milestone M1)*

```bash
pip install -r requirements.txt
python scripts/generate_synthetic.py --seed 42
streamlit run app/Home.py
```
