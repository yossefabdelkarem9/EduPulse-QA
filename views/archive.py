import plotly.express as px
import streamlit as st

from src import archive as arc
from src import data_loader as dl
from src import ui
from src.constants import SURVEY_QUESTIONS
from src.synthetic_documents import DOC_TYPES

st.title("📁 Quality Archive")
st.caption("Electronic archive of quality-assurance documents — search with TF-IDF + cosine "
           "similarity, automatic type suggestion with Naive Bayes.")

version = st.session_state.setdefault("archive_version", 0)
if msg := st.session_state.pop("archive_msg", None):
    st.success(msg)
index = ui.archive(version)
docs = index.docs
courses = ui.courses()

search_tab, upload_tab, survey_tab, eval_tab = st.tabs(
    ["🔎 Search & retrieve", "⬆️ Upload document", "📝 Course surveys", "📐 Model evaluation"])

# ───────────────────────────── search ─────────────────────────────
with search_tab:
    q = st.text_input("Search the archive", placeholder="e.g. course report data structures, "
                      "exam computer networks, محضر اجتماع")
    f1, f2, f3, f4 = st.columns(4)
    doc_type = f1.selectbox("Document type", ["All", *sorted(docs.doc_type.unique())])
    dept = f2.selectbox("Department", ["All", *sorted(docs.department.unique())])
    year = f3.selectbox("Academic year", ["All", *sorted(docs.academic_year.unique(), reverse=True)])
    course = f4.selectbox("Course", ["All", *sorted(c for c in docs.course_code.unique() if c)])
    results = index.search(q, {"doc_type": doc_type, "department": dept,
                               "academic_year": year, "course_code": course}, k=20)

    st.markdown(f"**{len(results)} document(s)**" + (" ranked by relevance" if q.strip() else ""))
    for d in results.itertuples():
        score = f" · relevance {d.score:.2f}" if q.strip() else ""
        with st.expander(f"{d.title}"):
            st.markdown(f"<span class='ep-muted'>{d.doc_id} · {d.doc_type} · {d.department} · "
                        f"{d.academic_year}{score}</span>", unsafe_allow_html=True)
            kw = index.keywords(d.doc_id)
            st.markdown("".join(f"<span class='ep-tag'>{k}</span>" for k in kw), unsafe_allow_html=True)
            st.text(d.text[:1500])
            path = dl.document_path(d.file_name)
            if path.exists():
                st.download_button("Download", path.read_bytes(), file_name=d.file_name,
                                   key=f"dl_{d.doc_id}")
            sim = index.similar(d.doc_id, 5)
            st.markdown("**Similar documents**")
            st.dataframe(sim[["doc_id", "title", "doc_type", "score"]], hide_index=True,
                         width="stretch",
                         column_config={"score": st.column_config.ProgressColumn(
                             "Similarity", min_value=0, max_value=1, format="%.2f")})

# ───────────────────────────── upload ─────────────────────────────
with upload_tab:
    file = st.file_uploader("Upload a QA document", type=["pdf", "docx", "txt"])
    if file is not None:
        data = file.getvalue()
        text = arc.extract_text(file.name, data)
        if not text.strip():
            st.warning("No text could be extracted (scanned PDF?). The file can still be stored.")
        suggested, conf = index.suggest_type(text or file.name)
        st.info(f"Suggested type: **{suggested}** (confidence {conf:.0%}) — Naive Bayes on TF-IDF")
        with st.form("upload_form"):
            title = st.text_input("Title", value=file.name.rsplit(".", 1)[0])
            c1, c2 = st.columns(2)
            types = sorted(set(DOC_TYPES) | set(docs.doc_type))
            dtype = c1.selectbox("Document type", types, index=types.index(suggested))
            code = c2.selectbox("Course (optional)", ["", *courses.course_code],
                                format_func=lambda c: ui.course_label(c) if c else "— none —")
            c3, c4 = st.columns(2)
            department = c3.selectbox("Department", ["QA Unit", "CS", "IS", "IT", "MM", "MATH",
                                                     "PHYS", "EE", "HUM", "CE"])
            ayear = c4.text_input("Academic year", value="2026/2027")
            with st.expander("Extracted text preview"):
                st.text(text[:2000] or "(empty)")
            if st.form_submit_button("Save to archive", type="primary"):
                doc_id = arc.add_document(file.name, data, title, dtype, department, code, ayear)
                st.session_state.archive_version += 1
                st.session_state.archive_msg = f"Saved as {doc_id}. It is now searchable."
                st.rerun()

# ───────────────────────────── surveys ─────────────────────────────
with survey_tab:
    srv = ui.surveys()
    qcols = [f"q{i + 1}" for i in range(len(SURVEY_QUESTIONS))]
    per_course = srv.groupby("course_code")[qcols].mean().mean(axis=1).rename("satisfaction")
    counts = srv.groupby("course_code").size().rename("responses")
    choice = st.selectbox("Course", per_course.index, format_func=ui.course_label)
    sub = srv[srv.course_code == choice]
    m1, m2, m3 = st.columns(3)
    m1.metric("Responses", f"{len(sub):,}")
    m2.metric("Overall satisfaction", f"{per_course[choice]:.2f} / 5")
    m3.metric("Rank among courses", f"{int(per_course.rank(ascending=False)[choice])} / {len(per_course)}")
    summary = arc.survey_summary(srv, choice)
    fig = ui.bar(summary, x="average", y="question", title=f"Average score per question — {choice}",
                 orientation="h", height=380)
    fig.update_xaxes(range=[1, 5], title="Average (1–5)")
    fig.update_yaxes(title=None, autorange="reversed")
    fig.update_traces(hovertemplate="%{y}: %{x:.2f}<extra></extra>")
    st.plotly_chart(fig, width="stretch")
    comments = sub[sub.comment.fillna("") != ""].comment.value_counts().head(6)
    if len(comments):
        st.markdown("**Most frequent student comments**")
        st.dataframe(comments.rename("count"), width="stretch")

    st.markdown("#### Satisfaction vs. grades across courses")
    diff = ui.enrollments().groupby("course_code").points.mean().rename("avg_points")
    joined = per_course.to_frame().join(diff).join(counts).dropna().reset_index()
    corr = joined.satisfaction.corr(joined.avg_points)
    fig = px.scatter(joined, x="avg_points", y="satisfaction", size="responses", hover_name="course_code",
                     color_discrete_sequence=[ui.SERIES[0]],
                     title=f"Courses with higher grades get higher satisfaction (r = {corr:.2f})")
    fig.update_traces(marker=dict(line=dict(width=2, color="white"), opacity=0.8))
    fig.update_xaxes(title="Average grade points")
    fig.update_yaxes(title="Satisfaction (1–5)")
    ui.show(fig, legend=False)

# ───────────────────────────── evaluation ─────────────────────────────
with eval_tab:
    @st.cache_data(show_spinner="Cross-validating the classifier…")
    def _eval(v):
        return arc.evaluate_classifier(dl.load_documents()), arc.evaluate_search(ui.archive(v))

    clf, srch = _eval(version)
    e1, e2, e3 = st.columns(3)
    e1.metric("Classifier accuracy (5-fold CV)", f"{clf['accuracy']:.1%}")
    e2.metric("Macro F1", f"{clf['macro_f1']:.2f}")
    e3.metric("Search Hit@5 (15 queries)", f"{srch['hit_at_5']:.0%}")
    fig = px.imshow(clf["confusion"], x=clf["labels"], y=clf["labels"], text_auto=True,
                    color_continuous_scale=ui.SEQUENTIAL, title="Confusion matrix — document type",
                    labels=dict(x="Predicted", y="Actual", color="Documents"))
    ui.show(fig, height=420, legend=False)
    with st.expander("Search test queries"):
        st.dataframe(srch["queries"], hide_index=True, width="stretch")
