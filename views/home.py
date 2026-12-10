import plotly.express as px
import streamlit as st

from src import data_loader as dl
from src import ui

st.title("EduPulse QA")
st.markdown("Smart Quality Assurance Automation & Academic Advising System — "
            "Faculty of Computers & Information, Assiut University")

summary = ui.student_summary()
active = summary[summary.status == "ACTIVE"]
docs = dl.load_documents()

c = st.columns(6)
c[0].metric("Students", f"{len(summary):,}")
c[1].metric("Active students", f"{len(active):,}")
c[2].metric("Average CGPA (active)", f"{active.cgpa.mean():.2f}")
c[3].metric("On probation", f"{active.on_probation.mean():.1%}")
c[4].metric("QA documents", f"{len(docs):,}")
c[5].metric("Survey responses", f"{len(ui.surveys()):,}")

st.write("")
cards = st.columns(3)
modules = [
    ("📁 Quality Archive", "views/archive.py",
     "Store, search and retrieve QA documents, with automatic document-type suggestion "
     "and course-survey summaries.", ["TF-IDF", "Cosine similarity", "Naive Bayes"]),
    ("📊 Performance Analytics", "views/analytics.py",
     "Discover student groups, relations between course outcomes and the course-taking "
     "sequences of strong vs. weak students.", ["K-Means", "Apriori", "PrefixSpan"]),
    ("🎓 Academic Advisor", "views/advisor.py",
     "Plan next term's registration: courses offered this term that the bylaw allows, ranked "
     "by their effect on the CGPA, with editable target grades (what-if).", ["Bylaw rules", "Timetables", "What-if CGPA"]),
]
for col, (title, page, text, tags) in zip(cards, modules):
    with col:
        tag_html = "".join(f"<span class='ep-tag'>{t}</span>" for t in tags)
        st.markdown(f"<div class='ep-card'><h4>{title}</h4><p>{text}</p>{tag_html}</div>",
                    unsafe_allow_html=True)
        st.page_link(page, label="Open", icon=":material/arrow_forward:")

st.divider()
left, right = st.columns(2)
with left:
    counts = active.groupby(["level", "major"]).size().reset_index(name="students")
    fig = px.bar(counts, x="level", y="students", color="major", title="Active students by level and major",
                 color_discrete_map=ui.MAJOR_COLORS,
                 category_orders={"major": ["CS", "IS", "IT", "MM", "Undeclared"]})
    fig.update_xaxes(title="Level", dtick=1)
    ui.show(fig)
with right:
    fig = px.histogram(active, x="cgpa", nbins=30, title="CGPA distribution (active students)",
                       color_discrete_sequence=[ui.SERIES[0]])
    fig.add_vline(x=2.0, line_dash="dot", line_color=ui.MUTED,
                  annotation_text="probation threshold 2.0", annotation_position="top left")
    fig.update_xaxes(title="CGPA")
    fig.update_yaxes(title="Students")
    ui.show(fig, legend=False)

with st.expander("Methodology — CRISP-DM"):
    st.markdown("""
| Phase | In this project |
|---|---|
| Business understanding | QA archive needs + academic advising under the 2011 credit-hour bylaw |
| Data understanding | Bylaw workbook + official timetables imported (113 courses, 4 majors, prerequisites, term offering) |
| Data preparation | Course-code cleaning, grade banding (Low/Mid/High), student features, transactions, sequences, TF-IDF |
| Modeling | K-Means · Apriori · PrefixSpan · Naive Bayes · TF-IDF retrieval; rule-based advisor |
| Evaluation | Silhouette, planted-pattern recovery, cross-validated accuracy, Hit@5, rule unit tests |
| Deployment | This Streamlit application; data source switchable in `config.yaml` |
""")
