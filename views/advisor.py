import streamlit as st

from src import ui
from src.advisor_panel import render
from src.config import get_config

st.title("🎓 Academic Advisor")
nt = get_config()["next_term"]
st.caption(f"Plans the registration for **{nt['term'].title()} {nt['year']}**: only courses the "
           "bylaw allows and that are offered this term. Set the grade you aim for in each course "
           "and see the effect on the CGPA.")

adv = ui.advisor()
summary = ui.student_summary()
active = summary[summary.status == "ACTIVE"].sort_values("student_id")

# ───────────────────────────── student selection ─────────────────────────────
f1, f2, f3, f4 = st.columns([1, 1, 1, 2])
only_prob = f1.toggle("Only students on probation", value=False)
major = f2.selectbox("Major", ["All", "CS", "IS", "IT", "MM", "Undeclared"])
level = f3.selectbox("Level", ["All", 1, 2, 3, 4], format_func=lambda v: v if v == "All" else f"Level {v}")
pool = active[active.on_probation] if only_prob else active
if major != "All":
    pool = pool[pool.major == major]
if level != "All":
    pool = pool[pool.level == level]
if pool.empty:
    st.info("No students match these filters.")
    st.stop()
labels = {r.student_id: f"{r.student_id} · L{r.level} · {r.major} · CGPA {r.cgpa:.2f}" + (" · probation" if r.on_probation else "")
          for r in pool.itertuples()}
default = 0 if level != "All" else next(
    (i for i, r in enumerate(pool.itertuples()) if 36 <= r.passed_hours < 108), 0)
sid = f4.selectbox("Student", list(labels), index=default, format_func=labels.get)

st_, history = adv.student_state(sid)
render(adv, st_, history, key=sid)
