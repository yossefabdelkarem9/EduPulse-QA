"""The data schema (ERD) the app expects — what real data must look like."""
import pandas as pd
import streamlit as st

from src import schema
from src.config import get_config

st.title("🗂️ Data Schema")
st.caption("Every table the app reads, its columns and how the tables connect. To move to real "
           "data, export one CSV per table with at least the **bold (required)** columns, put "
           f"them in a folder and set `data.dir` in config.yaml (now `{get_config()['data']['dir']}`). "
           "Full reference: docs/04_Data_Schema_ERD.md")

st.graphviz_chart(schema.erd_dot(), width="stretch")
st.caption("PK = primary key, FK = foreign key; bold = required, italic = optional. "
           "One row on the left side of an arrow has many rows on the right side.")

GROUPS = {
    "Student data (changes every term)": ["students", "enrollments"],
    "Bylaw & timetable (changes when the bylaw changes)": ["courses", "requirements",
                                                            "prerequisites", "study_plan"],
    "Quality assurance": ["surveys", "documents"],
}
for title, tables in GROUPS.items():
    st.subheader(title)
    for t in tables:
        with st.expander(f"**{t}.csv**", expanded=t in ("students", "enrollments")):
            st.dataframe(pd.DataFrame([{
                "Column": c.name, "Type": c.type, "Required": "✓" if c.required else "",
                "Key": c.key, "References": c.ref, "Description": c.desc,
            } for c in schema.TABLES[t]]), hide_index=True, width="stretch")
