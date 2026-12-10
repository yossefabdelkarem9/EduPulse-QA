"""EduPulse QA — run with:  streamlit run app.py"""
import streamlit as st

st.set_page_config(page_title="EduPulse QA", page_icon="🎓", layout="wide")

from src import ui  # noqa: E402

ui.css()
ui.ensure_data()

pages = [
    st.Page("views/home.py", title="Overview", icon=":material/home:", default=True),
    st.Page("views/archive.py", title="Quality Archive", icon=":material/folder_open:"),
    st.Page("views/analytics.py", title="Performance Analytics", icon=":material/insights:"),
    st.Page("views/advisor.py", title="Academic Advisor", icon=":material/school:"),
    st.Page("views/add_student.py", title="Add Student", icon=":material/person_add:"),
    st.Page("views/schema.py", title="Data Schema", icon=":material/schema:"),
]
nav = st.navigation(pages)
st.sidebar.markdown("### 🎓 EduPulse QA")
st.sidebar.caption("Smart QA automation & academic advising — FCI, Assiut University")
ui.data_source_badge()
nav.run()
