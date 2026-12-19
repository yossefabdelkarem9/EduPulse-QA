"""EduPulse QA — Smart Quality Assurance & Academic Advising System.
Run:  streamlit run app.py
"""
import io

import pandas as pd
import plotly.express as px
import streamlit as st

from src import data, mining, model
from src.advisor import expected_cgpa, grade_needed, graduation_path, plan_for
from src.data import CONFIG, TERM_NAMES
from src.generate_data import SURVEY_QUESTIONS
from src.rules import GENERAL, Catalog, LETTERS, POINTS, allowed_hours, elective_hours_done, nearest_letter, \
    remaining_requirements, student_status, study_plan, study_year

st.set_page_config(page_title="EduPulse QA", page_icon="🎓", layout="wide")

if not data.data_exists():
    with st.spinner("First run: generating synthetic data (about 30 s)…"):
        from src.generate_data import generate
        generate()


# ───────────────────────────── cached data ─────────────────────────────
@st.cache_data
def load():
    enr = data.enrollments()
    stu = data.students()
    status = {sid: student_status(g.to_dict("records")) for sid, g in enr.groupby("student_id")}
    stu["cgpa"] = stu.student_id.map(lambda s: status[s]["cgpa"] if s in status else 0.0)
    stu["level"] = stu.student_id.map(lambda s: status[s]["level"] if s in status else 1)
    stu["probation"] = stu.student_id.map(lambda s: status.get(s, {}).get("probation", False))
    # years 1-2 are general: the major is shown only from year 3 (see study_plan)
    stu["plan"] = [study_plan(status[s], m) if s in status else GENERAL for s, m in zip(stu.student_id, stu.major)]
    return enr, stu, data.courses(), data.surveys()


@st.cache_data
def clusters_features(enr):
    return mining.student_features(enr)


@st.cache_data
def frequent_itemsets(enr, min_support):
    return mining.apriori(mining.outcome_transactions(enr), min_support)


@st.cache_data
def sequences(enr, cgpa, focus):
    return mining.compare_sequences(enr, cgpa, focus)


@st.cache_resource
def machine_learning():
    """Trains the early-warning models once (about 10 s) and saves them to models/."""
    enr, students, _, _ = load()
    dataset = model.build_dataset(enr, students)
    risk, gpa = model.train_risk_models(dataset), model.train_gpa_models(dataset)
    model.save(risk, gpa)
    return dataset, risk, gpa


enr, students, courses, surveys = load()
catalog = Catalog(courses, data.plan(), data.prerequisites())
active = students[students.status == "ACTIVE"]

page = st.sidebar.radio("EduPulse QA", ["Overview", "Quality Archive", "Performance Analytics",
                                        "Student Record", "Academic Advisor"])
st.sidebar.caption(f"Data folder: `{CONFIG['data_dir']}`")


def pick_student(pool: pd.DataFrame, key: str) -> str | None:
    """Level + student selectors (shared by the Student Record and Advisor pages)."""
    f1, f2 = st.columns([1, 3])
    level = f1.selectbox("Level", [1, 2, 3, 4], key=f"{key}_level")
    pool = pool[pool.level == level].sort_values("student_id").set_index("student_id")
    if pool.empty:
        st.info("No students at this level.")
        return None
    return f2.selectbox("Student", pool.index, key=f"{key}_sid", format_func=lambda s: (
        f"{s} · {major_name(pool.plan[s])} · CGPA {pool.cgpa[s]:.2f}"
        + ("" if pool.status[s] == "ACTIVE" else f" · {pool.status[s]}")))


def major_name(plan: str) -> str:
    return "General (years 1-2)" if plan == GENERAL else plan


def graduation_progress(status: dict, major: str):
    """One progress bar per graduation requirement: mandatory courses and each elective group.
    In the general years: progress of the general plan (the major starts in year 3)."""
    if major == GENERAL:
        general = [c for c in catalog.plans[GENERAL] if c["type"] == "R"]
        done = sum(catalog.hours[c["code"]] for c in general if c["code"] in status["passed"])
        total = sum(catalog.hours[c["code"]] for c in general)
        st.progress(min(done / total, 1.0), text=f"**General years: {done} / {total} hours of general mandatory "
                    f"courses** · term {status['regular_terms'] + 1} of 4 · the major starts in year "
                    f"{CONFIG['major_from_year']}")
        return
    mandatory = [c for c in catalog.plans[major] if c["type"] == "R"]
    done_r = sum(catalog.hours[c["code"]] for c in mandatory if c["code"] in status["passed"])
    total_r = sum(catalog.hours[c["code"]] for c in mandatory)
    done_e = elective_hours_done(catalog, status, major)
    rows = [("Mandatory courses", done_r, total_r)] + [
        (f"Electives · {k}", min(done_e.get(k, 0), v), v) for k, v in CONFIG["elective_hours"].items()]
    total = sum(r[2] for r in rows)
    st.progress(min(sum(r[1] for r in rows) / total, 1.0),
                text=f"**Graduation: {sum(r[1] for r in rows)} / {total} hours**")
    cols = st.columns(len(rows))
    for col, (name, done, need) in zip(cols, rows):
        col.progress(min(done / need, 1.0) if need else 1.0, text=f"{name}: {done}/{need}")


# ───────────────────────────── Overview ─────────────────────────────
if page == "Overview":
    st.title("🎓 EduPulse QA")
    st.write("Quality-assurance archive, student-performance analytics and a GPA-improvement "
             "advisor for the Faculty of Computers & Information, Assiut University.")
    c = st.columns(4)
    c[0].metric("Students", len(students))
    c[1].metric("Active students", len(active))
    c[2].metric("Average CGPA (active)", f"{active.cgpa.mean():.2f}")
    c[3].metric("On probation", f"{active.probation.mean():.0%}")
    st.markdown("""
| Page | What it does | Data-mining technique |
|---|---|---|
| **Quality Archive** | store, search and retrieve QA documents; survey summary | TF-IDF + cosine similarity, Naive Bayes |
| **Performance Analytics** | patterns in student performance and course-taking sequences; early-warning models | K-Means, Apriori, sequential patterns, classification & regression with ensembles |
| **Academic Advisor** | courses that raise the CGPA, within credit hours, prerequisites and bylaw rules; risk and next-term GPA | bylaw rules + CGPA calculation + trained models |
""")
    schema_tab, explorer_tab, quality_tab = st.tabs(["Data schema", "Data explorer", "Data quality"])

    with schema_tab:
        st.caption("Every CSV file the app reads and how they connect (🔑 = key). Drawn from the "
                   "real file headers. To use real anonymized data, put files with the same columns "
                   "in a folder and set `data_dir` in config.yaml — no code change.")
        st.graphviz_chart(data.schema_dot(), width="stretch")

    with explorer_tab:
        tables = {"students": students.drop(columns=["probation"]), "enrollments": enr,
                  "courses": courses, "plan": data.plan(), "prerequisites": data.prerequisites(),
                  "surveys": surveys}
        name = st.selectbox("Table", list(tables))
        table = tables[name]
        numeric = table.select_dtypes("number").columns
        c = st.columns(3)
        c[0].metric("Rows", f"{len(table):,}")
        c[1].metric("Numerical columns", len(numeric))
        c[2].metric("Categorical columns", table.shape[1] - len(numeric))
        st.dataframe(pd.DataFrame({"type": table.dtypes.astype(str), "missing": table.isna().sum(),
                                   "unique values": table.nunique()}), width="stretch")
        a, b = st.columns(2)
        a.write("First records")
        a.dataframe(table.head(), hide_index=True)
        b.write("Last records")
        b.dataframe(table.tail(), hide_index=True)
        if len(numeric):
            st.write("Descriptive statistics")
            st.dataframe(table[numeric].describe().T.round(2), width="stretch")

    with quality_tab:
        raw = data.raw_enrollments()
        clean, report = data.clean_enrollments(raw)
        st.caption("`enrollments.csv` is read as it is, then `data.clean_enrollments` detects and "
                   "fixes each problem before any page uses the data.")
        st.dataframe(pd.Series(report, name="count"), width="stretch")
        st.markdown("""
- **Course codes** `cs141 ` → `CS141` (strip spaces, upper case) — otherwise the course is not found in the bylaw.
- **Term names** `First term`, `Term 2` → `FIRST`, `SECOND` — one spelling per category.
- **Duplicate rows** removed — the same grade entered twice would count twice in the CGPA.
- **Invalid marks** (> 100 or < 0) are typing errors → treated as missing.
- **Missing marks** filled from the letter grade (the official grade): lowest mark of that letter.
- **IQR outliers** are only reported: very low marks are real failures, removing them would hide weak students.
""")
        fig = px.box(raw.assign(mark=pd.to_numeric(raw.mark, errors="coerce")), y="mark", points="outliers",
                     title="Marks before cleaning (values above 100 are typing errors)")
        st.plotly_chart(fig, width="stretch")
        st.download_button("Download clean enrollments (CSV)", clean.to_csv(index=False),
                           file_name="enrollments_clean.csv", mime="text/csv")


# ───────────────────────────── Quality Archive ─────────────────────────────
elif page == "Quality Archive":
    st.title("📁 Quality Archive")
    docs = data.documents()
    search_tab, upload_tab, survey_tab = st.tabs(["Search", "Upload", "Course surveys"])

    with search_tab:
        query = st.text_input("Search documents", placeholder="e.g. course report programming")
        f1, f2 = st.columns(2)
        doc_type = f1.selectbox("Type", ["All", *sorted(docs.doc_type.unique())])
        year = f2.selectbox("Academic year", ["All", *sorted(docs.academic_year.unique())])
        shown = docs if not query else mining.search(docs, query, top=50)
        if doc_type != "All":
            shown = shown[shown.doc_type == doc_type]
        if year != "All":
            shown = shown[shown.academic_year == year]
        st.caption(f"{len(shown)} documents" + (" — ranked by cosine similarity" if query else ""))
        for d in shown.head(20).itertuples():
            with st.expander(d.title):
                st.text(d.text)
                st.download_button("Download", d.text, file_name=f"{d.doc_id}.txt", key=d.doc_id)

    with upload_tab:
        classifier, evaluation = mining.document_classifier(docs)
        st.caption(f"The document type is suggested by Naive Bayes "
                   f"(5-fold cross-validated accuracy {evaluation['accuracy']:.0%}).")
        with st.expander("Classifier evaluation: precision, recall, F1 and confusion matrix"):
            st.dataframe(evaluation["report"], width="stretch")
            st.plotly_chart(px.imshow(evaluation["confusion"], text_auto=True, color_continuous_scale="Blues",
                                      labels={"x": "Predicted", "y": "Actual"}), width="stretch")
        file = st.file_uploader("Upload a document", type=["txt", "pdf"])
        if file:
            if file.name.endswith(".pdf"):
                from pypdf import PdfReader
                text = "\n".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(file.read())).pages)
            else:
                text = file.read().decode("utf-8", errors="ignore")
            suggested = classifier.predict([text])[0]
            with st.form("save"):
                title = st.text_input("Title", file.name.rsplit(".", 1)[0])
                types = sorted(docs.doc_type.unique())
                kind = st.selectbox("Type (suggested)", types, index=types.index(suggested))
                code = st.selectbox("Course", ["", *courses.code])
                year = st.text_input("Academic year", "2026/2027")
                if st.form_submit_button("Save to archive"):
                    new = {"doc_id": f"D{len(docs) + 1:03d}", "title": title, "doc_type": kind,
                           "code": code, "academic_year": year, "text": text}
                    data.save_documents(pd.concat([docs, pd.DataFrame([new])]))
                    st.success("Saved. It is now searchable.")

    with survey_tab:
        code = st.selectbox("Course", sorted(surveys.code.unique()))
        answers = surveys[surveys.code == code]
        avg = answers[[f"q{i + 1}" for i in range(len(SURVEY_QUESTIONS))]].mean()
        st.metric("Responses", len(answers))
        fig = px.bar(x=avg.values, y=SURVEY_QUESTIONS, orientation="h", range_x=[1, 5],
                     labels={"x": "Average score (1–5)", "y": ""}, title=f"Survey results — {code}")
        st.plotly_chart(fig, width="stretch")
        comments = answers.comment.dropna()
        st.write("Comments:", ", ".join(comments[comments != ""].value_counts().index[:5]) or "—")


# ───────────────────────────── Performance Analytics ─────────────────────────────
elif page == "Performance Analytics":
    st.title("📊 Performance Analytics")
    tabs = st.tabs(["Overview", "Explore & visualize", "Clustering (K-Means)",
                    "Association rules (Apriori)", "Course sequences", "Machine learning"])

    with tabs[0]:
        a, b = st.columns(2)
        grades = enr.letter.value_counts().reindex(LETTERS, fill_value=0)
        a.plotly_chart(px.bar(x=grades.index, y=grades.values, title="Grade distribution",
                              labels={"x": "Grade", "y": "Enrollments"}), width="stretch")
        b.plotly_chart(px.box(students, x="major", y="cgpa", title="CGPA by major"),
                       width="stretch")
        st.subheader("Hardest courses (first attempt)")
        st.dataframe(mining.course_statistics(enr, courses).head(10), hide_index=True)
        per_term = enr.groupby(["academic_year", "term"]).points.mean().reset_index()
        per_term["term"] = per_term.academic_year + " " + per_term.term.map(TERM_NAMES)
        st.plotly_chart(px.line(per_term, x="term", y="points", markers=True,
                                title="Average grade points per term",
                                labels={"term": "", "points": "Average points"}), width="stretch")

    with tabs[1]:
        table = students.drop(columns="cgpa").join(clusters_features(enr), on="student_id").dropna()
        numeric = ["cgpa", "math_avg", "programming_avg", "failed_courses", "level", "intake_year"]
        st.plotly_chart(px.imshow(table[numeric].corr().round(2), text_auto=True, zmin=-1, zmax=1,
                                  color_continuous_scale="RdBu", title="Correlation between student variables"),
                        width="stretch")
        st.caption("Math and programming averages move with the CGPA; failed courses move against it.")
        f = st.columns(4)
        majors = f[0].multiselect("Major", sorted(table.major.unique()), default=sorted(table.major.unique()))
        state = f[1].multiselect("Status", sorted(table.status.unique()), default=["ACTIVE", "GRADUATED"])
        kind = f[2].selectbox("Chart", ["Histogram", "Box plot", "Scatter plot", "Bar chart (count)", "Pie chart"])
        column = f[3].selectbox("Column", numeric if kind != "Bar chart (count)" and kind != "Pie chart"
                                else ["major", "status", "level", "intake_year"])
        shown = table[table.major.isin(majors) & table.status.isin(state)]
        if kind == "Histogram":
            fig = px.histogram(shown, x=column, color="major", barmode="overlay", title=f"Distribution of {column}")
        elif kind == "Box plot":
            fig = px.box(shown, x="major", y=column, color="major", title=f"{column} by major")
        elif kind == "Scatter plot":
            other = st.selectbox("Y axis", [c for c in numeric if c != column])
            fig = px.scatter(shown, x=column, y=other, color="major", opacity=0.6,
                             title=f"{other} against {column}")
        elif kind == "Bar chart (count)":
            counts = shown[column].astype(str).value_counts().sort_index()
            fig = px.bar(x=counts.index, y=counts.values, labels={"x": column, "y": "Students"},
                         title=f"Students per {column}")
        else:
            counts = shown[column].astype(str).value_counts()
            fig = px.pie(names=counts.index, values=counts.values, title=f"Students per {column}")
        st.plotly_chart(fig, width="stretch")
        st.caption(f"{len(shown)} students. Every chart can be downloaded as PNG from its toolbar (camera icon).")
        st.write("Group-by: average per major")
        st.dataframe(shown.groupby("major")[["cgpa", "math_avg", "programming_avg", "failed_courses"]]
                     .agg(["mean", "median", "std"]).round(2), width="stretch")

    with tabs[2]:
        features = clusters_features(enr)
        k = st.slider("Number of clusters k", 2, 6, 4)
        result = mining.cluster_students(features, k)
        m1, m2 = st.columns(2)
        m1.metric("Silhouette score", f"{result['silhouette']:.2f}",
                  help="-1 … 1; higher = better separated clusters")
        m2.metric("Davies-Bouldin index", f"{result['davies_bouldin']:.2f}",
                  help="0 … ∞; lower = more compact, better separated clusters")
        fig = px.scatter(x=result["x"], y=result["y"], color=result["labels"].astype(str),
                         labels={"x": "PC 1", "y": "PC 2", "color": "Cluster"},
                         title="Students (features reduced to 2-D with PCA)")
        st.plotly_chart(fig, width="stretch")
        st.write("Cluster profiles (averages):")
        st.dataframe(result["profile"])

    with tabs[3]:
        st.caption("Each student is a transaction; items are course outcomes: High (≥ B+), "
                   "Mid (C … B), Low (< C).")
        c1, c2 = st.columns(2)
        support = c1.slider("Minimum support", 0.05, 0.3, 0.1, 0.01)
        confidence = c2.slider("Minimum confidence", 0.5, 1.0, 0.6, 0.05)
        frequent = frequent_itemsets(enr, support)
        rules = mining.association_rules(frequent, confidence)
        if st.checkbox("Only rules that predict a Low grade (early warning)", True):
            rules = rules[rules.then.str.endswith("=Low")]
        st.caption(f"{len(frequent)} frequent itemsets, {len(rules)} rules")
        st.dataframe(rules.head(50), hide_index=True, width="stretch")

    with tabs[4]:
        st.caption("Pattern A → B = course A was taken in an earlier term than B. Compared between "
                   "the top 25% and bottom 25% of students by CGPA.")
        focus = st.multiselect("Courses", courses.code, default=["IT101", "CS141", "CS241", "CS211",
                                                                  "MATH101", "MATH102", "CS201"])
        cgpa = students.set_index("student_id").cgpa
        table = sequences(enr, cgpa, focus)
        st.write("More common among **weak** students:")
        st.dataframe(table.head(10).round(2))
        st.write("More common among **strong** students:")
        st.dataframe(table.tail(10).iloc[::-1].round(2))

    with tabs[5]:
        with st.spinner("Training the models (first time only)…"):
            dataset, risk, gpa = machine_learning()
        st.markdown(f"""
**Problem.** After each term, predict the student's **next** term:
1. **Risk** (classification): will the CGPA after next term be below {CONFIG['probation_cgpa']}? The probability gives the severity (Low < 30% ≤ Medium < 60% ≤ High).
2. **Next-term GPA** (regression).

**Data.** {len(dataset):,} snapshots (one per student per term). Features: CGPA, last term GPA, passed hours, failed courses, math and programming averages, terms done, probation, hours registered next term, major.
Only what is known at that moment is used (no leakage). Split 80/20 **by student** ({risk['train_rows']:,} train / {risk['test_rows']:,} test).
**Preprocessing:** StandardScaler for numbers, One-Hot for the major; `class_weight="balanced"` because only {risk['risk_share']:.0%} of the snapshots are at risk.
""")
        st.subheader("1. Risk — classification")
        st.dataframe(risk["table"], width="stretch")
        st.success(f"Best by F1: **{risk['best']}**. F1 is used because the classes are imbalanced: "
                   "accuracy would look high even for a model that never predicts risk.")
        a, b = st.columns(2)
        a.plotly_chart(px.imshow(risk["confusion"], text_auto=True, color_continuous_scale="Blues",
                                 x=["Not at risk", "At risk"], y=["Not at risk", "At risk"],
                                 labels={"x": "Predicted", "y": "Actual"},
                                 title=f"Confusion matrix — {risk['best']}"), width="stretch")
        roc = pd.concat([pd.DataFrame({"FPR": f, "TPR": t, "model": n}) for n, (f, t) in risk["roc"].items()])
        b.plotly_chart(px.line(roc, x="FPR", y="TPR", color="model", title="ROC curves")
                       .update_layout(legend=dict(orientation="h", y=-0.25)), width="stretch")
        st.plotly_chart(px.bar(risk["importance"], orientation="h", title="Feature importance (permutation)",
                               labels={"value": "F1 drop when shuffled", "index": ""}), width="stretch")
        st.subheader("2. Next-term GPA — regression")
        st.dataframe(gpa["table"], width="stretch")
        st.success(f"Best by RMSE: **{gpa['best']}**.")
        st.plotly_chart(px.scatter(x=gpa["actual"], y=gpa["predicted"], opacity=0.3,
                                   labels={"x": "Actual next-term GPA", "y": "Predicted"},
                                   title="Predicted vs actual (test set)"), width="stretch")
        st.markdown("""
**Did the ensembles help?** Gradient Boosting (boosting) gives the best F1 and the lowest error, but only by a little:
the CGPA alone explains most of the risk, so simple models are already strong. Random Forest (bagging, tuned with
GridSearchCV) is as good as Logistic Regression. **Limitations:** the data is synthetic; a student's effort next term
is unknown, so the GPA error is about ±0.4.
""")
        d = st.columns(3)
        d[0].download_button("Risk metrics (CSV)", risk["table"].to_csv(), "risk_metrics.csv")
        d[1].download_button("GPA metrics (CSV)", gpa["table"].to_csv(), "gpa_metrics.csv")
        d[2].download_button("Trained risk model (.joblib)",
                             (model.MODELS_DIR / "risk_model.joblib").read_bytes(), "risk_model.joblib")


# ───────────────────────────── Student Record ─────────────────────────────
elif page == "Student Record":
    st.title("📜 Student Record")
    st.caption("The student's path term by term: courses, grades, term GPA and CGPA after each term.")
    sid = pick_student(students, "record")
    if sid is None:
        st.stop()
    info = students.set_index("student_id").loc[sid]
    records = enr[enr.student_id == sid].sort_values(["term_index", "code"])
    status = student_status(records.to_dict("records"))

    c = st.columns(5)
    c[0].metric("Major", major_name(info.plan))
    c[1].metric("Status", info.status.title())
    c[2].metric("CGPA", f"{status['cgpa']:.2f}")
    c[3].metric("Passed hours", status["passed_hours"])
    c[4].metric("Failed now", len(status["failed"]), help="Failed courses not passed yet")
    graduation_progress(status, info.plan)

    # term-by-term summary
    terms, seen = [], set()
    for t, g in records.groupby("term_index", sort=True):
        upto = records[records.term_index <= t].to_dict("records")
        term_gpa = (g.points * g.hours).sum() / g.hours.sum()
        terms.append({"term": f"{TERM_NAMES[g.term.iloc[0]]} {g.academic_year.iloc[0]}", "courses": len(g),
                      "hours": int(g.hours.sum()), "failed": int((g.letter == "F").sum()),
                      "term GPA": round(term_gpa, 2), "CGPA": round(student_status(upto)["cgpa"], 2)})
    summary = pd.DataFrame(terms)
    left, right = st.columns([3, 2])
    left.dataframe(summary, hide_index=True, width="stretch")
    fig = px.line(summary, x="term", y=["term GPA", "CGPA"], markers=True, range_y=[0, 4])
    fig.add_hline(y=CONFIG["probation_cgpa"], line_dash="dot", annotation_text="probation")
    fig.update_layout(height=320, xaxis_title=None, yaxis_title=None, legend_title=None,
                      legend=dict(orientation="h", y=1.1), margin=dict(t=30, b=0))
    right.plotly_chart(fig, width="stretch")

    # each term on its own
    names = courses.set_index("code").name_en
    for (t, g), row in zip(records.groupby("term_index", sort=True), terms):
        icon = "🔴" if row["failed"] else ("🟢" if row["term GPA"] >= 3 else "🔵")
        icon += " ☀️" if g.term.iloc[0] == "SUMMER" else ""
        with st.expander(f"{icon} {row['term']} — {row['hours']} h · term GPA {row['term GPA']:.2f} · "
                         f"CGPA {row['CGPA']:.2f}" + (f" · {row['failed']} failed" if row["failed"] else "")):
            table = g.assign(name=g.code.map(names), result=[
                "Failed" if l == "F" else ("Retake" if c in seen else "Passed") for c, l in zip(g.code, g.letter)],
                prerequisites=[", ".join(sorted(catalog.prereqs.get(c, ()))) or "—" for c in g.code])
            seen |= set(g.code)
            st.dataframe(table[["code", "name", "hours", "mark", "letter", "points", "result", "prerequisites"]],
                         hide_index=True, width="stretch")
    if status["failed"]:
        st.warning("Still to retake: " + ", ".join(sorted(status["failed"])))


# ───────────────────────────── Academic Advisor ─────────────────────────────
else:
    st.title("🎓 Academic Advisor")
    year, term = data.registration_term(enr)                 # set in config.yaml (next_term)
    sid = pick_student(active, "advisor")
    if sid is None:
        st.stop()
    major = students.set_index("student_id").major[sid]
    records = enr[enr.student_id == sid].to_dict("records")
    status = student_status(records)
    plan_name = study_plan(status, major, term)
    low, high = allowed_hours(status, term)
    left = remaining_requirements(catalog, status, plan_name)
    st.info(f"📅 Registration for **{data.term_label(year, term)}** — "
            + ("summer term: courses of both terms, no minimum, "
               if term == "SUMMER" else f"only courses offered in the {TERM_NAMES[term]}, ")
            + (f"{low}–{high} hours." if low != high else f"{high} hours.")
            + f" Year {study_year(status, term)}: no course of a later year"
            + (" (years 3-4: an elective at most one year early)." if plan_name != GENERAL else ".")
            + (" Years 1-2: general courses only (the major starts in year 3)." if plan_name == GENERAL else ""))
    if term == "SUMMER" and not high:
        st.warning("No summer for this student: summer is only for a student who failed a course or "
                   f"passed fewer than {CONFIG['max_hours']} hours per term.")
        st.stop()

    c = st.columns(4)
    c[0].metric("Major", major_name(plan_name))
    c[1].metric("CGPA", f"{status['cgpa']:.2f}")
    c[2].metric("Passed hours", status["passed_hours"])
    c[3].metric(f"Max hours · {TERM_NAMES[term]}", high)
    if status["probation"]:
        st.warning(f"Academic probation (CGPA < {CONFIG['probation_cgpa']}): max {high} hours.")
    graduation_progress(status, plan_name)

    course_avg = enr.groupby("code").points.mean().to_dict()
    plan = plan_for(catalog, status, major, term, course_avg)
    if plan.empty:
        st.info("No eligible courses this term.")
        st.stop()
    eligible = plan
    plan["usual"] = plan.usual_points.map(lambda p: nearest_letter(p) if p == p else "—")

    def why(c):
        """One short reason per course, in the order the advisor uses."""
        opens = f" · opens {c.unlocks} course{'s' * (c.unlocks > 1)}" if c.unlocks else ""
        if c.kind == "Retake (F)":
            return "Failed — must be retaken" + opens
        if c.kind == "Improve grade":
            return f"Improvement retake (+{c.cgpa_effect:.2f} CGPA)"
        if c.type == "R":
            return "Mandatory" + opens
        if c.prereq_of_mandatory:
            return "Elective needed for a mandatory course" + opens
        need = left["electives"].get(c.category, 0)
        return f"Elective {c.category}: {need} h still needed" if need else f"Elective {c.category}: already complete"
    plan["why"] = [why(c) for c in plan.itertuples()]

    st.write("**Eligible courses** — the recommended plan is ticked (most important first); "
             "edit ticks and target grades:")
    edited = st.data_editor(
        plan[["recommended", "code", "name_en", "hours", "why", "usual", "target"]],
        key=sid, hide_index=True, width="stretch",
        disabled=["code", "name_en", "hours", "why", "usual"],
        column_config={"recommended": st.column_config.CheckboxColumn("Register"),
                       "why": "Why", "usual": "Usual grade",
                       "target": st.column_config.SelectboxColumn("Target grade", options=LETTERS)})

    chosen = plan[edited.recommended.values].assign(
        target_points=edited.target[edited.recommended.values].map(POINTS).values)
    hours = int(chosen.hours.sum())
    new_cgpa = expected_cgpa(status, chosen)
    m = st.columns(3)
    m[0].metric("Current CGPA", f"{status['cgpa']:.2f}")
    m[1].metric("Expected CGPA", f"{new_cgpa:.2f}", f"{new_cgpa - status['cgpa']:+.2f}")
    m[2].metric("Hours", f"{hours} / {high}")
    _, risk, gpa = machine_learning()
    forecast = model.predict_student(risk["model"], gpa["model"], enr[enr.student_id == sid].to_dict("records"),
                                     major, hours)
    icon = {"Low": "🟢", "Medium": "🟠", "High": "🔴"}[forecast["severity"]]
    p = st.columns(2)
    p[0].metric("Risk next term (model)", f"{icon} {forecast['severity']} ({forecast['risk_probability']:.0%})",
                help=f"{risk['best']}: probability that the CGPA after next term is below "
                     f"{CONFIG['probation_cgpa']}. Low < 30% ≤ Medium < 60% ≤ High.")
    p[1].metric("Predicted next-term GPA (model)", f"{forecast['next_gpa']:.2f}",
                help=f"{gpa['best']} prediction from the student's history and the hours selected. "
                     "The target grades above are a what-if; this is what usually happens.")
    if hours > high:
        st.error(f"Too many hours: the maximum is {high}.")
    elif hours < min(low, left["hours"]) and eligible.hours.sum() >= min(low, left["hours"]):
        st.warning(f"The minimum load is {low} hours.")
    if any(eligible.kind.eq("Retake (F)") & ~eligible.code.isin(chosen.code)):
        st.warning("A failed course must be retaken.")

    goal = st.number_input("Goal CGPA", 0.0, 4.0, min(4.0, round(max(2.0, status["cgpa"] + 0.1), 1)), 0.1)
    needed = grade_needed(status, chosen, goal) if len(chosen) else None
    st.info(f"To reach {goal:.2f}, the student needs at least **{needed}** in every selected course."
            if needed else f"A CGPA of {goal:.2f} cannot be reached this term with these courses.")

    # road to graduation: the same advice repeated term after term
    general = plan_name == GENERAL
    st.subheader("🧭 Road to the major (end of year 2)" if general else "🧭 Road to graduation")
    st.caption((f"Still needed: **{left['hours']} hours** ({len(left['mandatory'])} mandatory courses + "
                f"{sum(left['electives'].values())} elective hours). " if not general else "")
               + f"Assumes the recommended plan every term and grade {CONFIG['default_target_grade']} "
               f"in every course; a summer (up to {CONFIG['summer_max_hours']} h) only while the student is behind.")
    path = graduation_path(catalog, records, major, year, term, course_avg)
    if path is None:
        st.error("No path found within 16 terms — check the student's plan manually.")
    elif path:
        st.dataframe(pd.DataFrame([{"#": i + 1, "term": p["term"], "hours": p["hours"],
                                    "courses": ", ".join(p["courses"]), "expected CGPA": round(p["cgpa"], 2)}
                                   for i, p in enumerate(path)]), hide_index=True, width="stretch")
        regular = sum(not p["term"].startswith(TERM_NAMES["SUMMER"]) for p in path)
        summers = len(path) - regular
        when = (f"**{regular} more term{'s' * (regular > 1)}**"
                + (f" + {summers} summer{'s' * (summers > 1)}" if summers else "") + f" ({path[-1]['term']})")
        st.success(f"General years done after {when}; the major starts in year {CONFIG['major_from_year']}."
                   if general else f"Expected to graduate after {when}, with a CGPA of about {path[-1]['cgpa']:.2f}.")
