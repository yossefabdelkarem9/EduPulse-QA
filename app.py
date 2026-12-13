"""EduPulse QA — Smart Quality Assurance & Academic Advising System.
Run:  streamlit run app.py
"""
import io

import pandas as pd
import plotly.express as px
import streamlit as st

from src import data, mining
from src.advisor import expected_cgpa, grade_needed, recommend
from src.data import CONFIG
from src.generate_data import SURVEY_QUESTIONS
from src.rules import Catalog, LETTERS, POINTS, allowed_hours, eligible_courses, nearest_letter, \
    student_status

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


enr, students, courses, surveys = load()
catalog = Catalog(courses, data.plan(), data.prerequisites())
active = students[students.status == "ACTIVE"]

page = st.sidebar.radio("EduPulse QA", ["Overview", "Quality Archive", "Performance Analytics",
                                        "Academic Advisor"])
st.sidebar.caption(f"Data folder: `{CONFIG['data_dir']}`")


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
| **Performance Analytics** | patterns in student performance and course-taking sequences | K-Means, Apriori, sequential patterns |
| **Academic Advisor** | courses that raise the CGPA, within credit hours, prerequisites and bylaw rules | bylaw rules + CGPA calculation |
""")
    st.caption("All records are synthetic, generated on the real bylaw structure. Set `data_dir` "
               "in config.yaml to use real anonymized data — no code change.")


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
        model, accuracy = mining.document_classifier(docs)
        st.caption(f"The document type is suggested by Naive Bayes (5-fold accuracy {accuracy:.0%}).")
        file = st.file_uploader("Upload a document", type=["txt", "pdf"])
        if file:
            if file.name.endswith(".pdf"):
                from pypdf import PdfReader
                text = "\n".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(file.read())).pages)
            else:
                text = file.read().decode("utf-8", errors="ignore")
            suggested = model.predict([text])[0]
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
    tabs = st.tabs(["Overview", "Clustering (K-Means)", "Association rules (Apriori)",
                    "Course sequences"])

    with tabs[0]:
        a, b = st.columns(2)
        grades = enr.letter.value_counts().reindex(LETTERS, fill_value=0)
        a.plotly_chart(px.bar(x=grades.index, y=grades.values, title="Grade distribution",
                              labels={"x": "Grade", "y": "Enrollments"}), width="stretch")
        b.plotly_chart(px.box(students, x="major", y="cgpa", title="CGPA by major"),
                       width="stretch")
        st.subheader("Hardest courses (first attempt)")
        st.dataframe(mining.course_statistics(enr, courses).head(10), hide_index=True)

    with tabs[1]:
        features = clusters_features(enr)
        k = st.slider("Number of clusters k", 2, 6, 4)
        result = mining.cluster_students(features, k)
        st.metric("Silhouette score", f"{result['silhouette']:.2f}",
                  help="-1 … 1; higher = better separated clusters")
        fig = px.scatter(x=result["x"], y=result["y"], color=result["labels"].astype(str),
                         labels={"x": "PC 1", "y": "PC 2", "color": "Cluster"},
                         title="Students (features reduced to 2-D with PCA)")
        st.plotly_chart(fig, width="stretch")
        st.write("Cluster profiles (averages):")
        st.dataframe(result["profile"])

    with tabs[2]:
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

    with tabs[3]:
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


# ───────────────────────────── Academic Advisor ─────────────────────────────
else:
    term = CONFIG["next_term"]
    st.title("🎓 Academic Advisor")
    st.caption(f"Plans the **{term.title()}** registration: only courses the bylaw allows and that "
               "are offered this term. Change the target grades to see the effect on the CGPA.")
    f1, f2 = st.columns([1, 3])
    level = f1.selectbox("Level", [1, 2, 3, 4])
    pool = active[active.level == level].sort_values("student_id")
    if pool.empty:
        st.info("No active students at this level.")
        st.stop()
    sid = f2.selectbox("Student", pool.student_id, format_func=lambda s: (
        f"{s} · {pool.set_index('student_id').major[s]} · CGPA {pool.set_index('student_id').cgpa[s]:.2f}"))
    major = students.set_index("student_id").major[sid]
    status = student_status(enr[enr.student_id == sid].to_dict("records"))
    low, high = allowed_hours(status)

    c = st.columns(4)
    c[0].metric("Major", major)
    c[1].metric("CGPA", f"{status['cgpa']:.2f}")
    c[2].metric("Passed hours", status["passed_hours"])
    c[3].metric("Max hours this term", high)
    if status["probation"]:
        st.warning(f"Academic probation (CGPA < {CONFIG['probation_cgpa']}): max {high} hours.")

    eligible = eligible_courses(catalog, status, major, term)
    if eligible.empty:
        st.info("No eligible courses this term.")
        st.stop()
    course_avg = enr.groupby("code").points.mean().to_dict()
    plan = recommend(status, eligible, course_avg, high)
    plan["usual"] = plan.usual_points.map(lambda p: nearest_letter(p) if p == p else "—")

    st.write("**Eligible courses** — the recommended plan is ticked; edit ticks and target grades:")
    edited = st.data_editor(
        plan[["recommended", "code", "name_en", "hours", "kind", "type", "usual", "target"]],
        key=sid, hide_index=True, width="stretch",
        disabled=["code", "name_en", "hours", "kind", "type", "usual"],
        column_config={"recommended": st.column_config.CheckboxColumn("Register"),
                       "type": "R/E", "usual": "Usual grade",
                       "target": st.column_config.SelectboxColumn("Target grade", options=LETTERS)})

    chosen = plan[edited.recommended.values].assign(
        target_points=edited.target[edited.recommended.values].map(POINTS).values)
    hours = int(chosen.hours.sum())
    new_cgpa = expected_cgpa(status, chosen)
    m = st.columns(3)
    m[0].metric("Current CGPA", f"{status['cgpa']:.2f}")
    m[1].metric("Expected CGPA", f"{new_cgpa:.2f}", f"{new_cgpa - status['cgpa']:+.2f}")
    m[2].metric("Hours", f"{hours} / {high}")
    if hours > high:
        st.error(f"Too many hours: the maximum is {high}.")
    elif hours < low <= eligible.hours.sum():
        st.warning(f"The minimum load is {low} hours.")
    if any(eligible.kind.eq("Retake (F)") & ~eligible.code.isin(chosen.code)):
        st.warning("A failed course must be retaken.")

    goal = st.number_input("Goal CGPA", 0.0, 4.0, round(max(2.0, status["cgpa"] + 0.1), 1), 0.1)
    needed = grade_needed(status, chosen, goal) if len(chosen) else None
    st.info(f"To reach {goal:.2f}, the student needs at least **{needed}** in every selected course."
            if needed else f"A CGPA of {goal:.2f} cannot be reached this term with these courses.")
