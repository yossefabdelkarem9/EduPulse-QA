import pandas as pd
import plotly.express as px
import streamlit as st

from src import ui
from src.advisor import cgpa_effect
from src.config import get_config
from src.constants import CATEGORY_NAMES, KIND_LABELS

TERM_NAMES = {"FALL": "Fall", "SPRING": "Spring", "BOTH": "Fall & Spring", "SUMMER": "Summer"}

st.title("🎓 Academic Advisor")
nt = get_config()["next_term"]
st.caption(f"Plans the registration for **{nt['term'].title()} {nt['year']}**: only courses the "
           "bylaw allows and that are offered this term. Set the grade you aim for in each course "
           "and see the effect on the CGPA.")

adv = ui.advisor()
bylaw = adv.bylaw
letters = [l for _, l, _ in sorted(bylaw.cfg["grade_scale"], key=lambda r: -r[0])]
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
letter, desc = bylaw.standing(st_.cgpa)
lo, hi = bylaw.allowed_hours(st_, nt["term"])

c = st.columns(6)
c[0].metric("Major", st_.major or "Undeclared")
c[1].metric("Level", st_.level)
c[2].metric(f"Passed hours (of {bylaw.cfg['total_hours']})", st_.passed_hours)
c[3].metric("CGPA", f"{st_.cgpa:.2f}")
c[4].metric(f"Standing ({desc})", letter)
c[5].metric("Probation", "Yes" if st_.on_probation else "No")
if st_.on_probation:
    st.warning(f"On academic probation (CGPA < {bylaw.cfg['probation_cgpa']}): registration is "
               f"limited to {hi} credit hours (bylaw Art. 17).")

plan_tab, prog_tab, hist_tab = st.tabs(["Registration plan", "Degree progress", "Transcript"])

# ───────────────────────────── plan + what-if ─────────────────────────────
with plan_tab:
    s1, s2 = st.columns([2, 1])
    with s1:
        if lo == hi:
            hours = hi
            st.markdown(f"Credit hours this term: **{hours}** (fixed by the bylaw)")
        else:
            hours = st.slider("Credit hours to register", lo, hi, hi,
                              help=f"Bylaw: between {lo} and {hi} hours this term.")
    default_letter = s2.selectbox("Assume this grade in every course", letters,
                                  index=letters.index(adv.default_letter),
                                  help="Starting target grade; change any course below.")
    rec = adv.recommend(sid, hours, targets={c: default_letter for c in bylaw.course_info})
    cand = rec.candidates

    if cand.empty:
        if bylaw.is_graduated(st_):
            st.success("All degree requirements are complete — the student is ready to graduate.")
        else:
            st.info("No eligible courses are offered this term.")
        st.stop()

    in_plan = set(rec.plan.course_code)
    table = cand.assign(
        register=cand.course_code.isin(in_plan),
        course=cand.course_code + " — " + cand.name_en,
        type=cand.kind.map(KIND_LABELS),
        category=cand.category.map(CATEGORY_NAMES),
        offered=cand.course_code.map(lambda c: TERM_NAMES[bylaw.course_info[c]["term_offered"]]),
        avg=cand.course_avg.map(lambda p: bylaw.letter_for_points(p) if p == p else "—"),
        timetable=cand.in_timetable.map({True: "✓", False: ""}),
    ).sort_values(["register", "priority"], ascending=False).reset_index(drop=True)

    scheduled = bylaw.timetable_courses(nt["term"], st_.level)
    st.markdown("**Eligible courses** — the recommended plan is ticked. Tick / untick courses and "
                "change the target grade to try other plans.")
    if scheduled:
        st.caption(f"Level {st_.level} timetable for {nt['term'].title()}: "
                   + ", ".join(sorted(scheduled)))
    version = st.session_state.get(f"reset_{sid}", 0)
    edited = st.data_editor(
        table[["register", "course", "credit_hours", "target_letter", "type", "timetable", "avg",
               "offered", "category", "name_ar", "reason"]],
        key=f"plan_{sid}_{hours}_{default_letter}_{version}",
        hide_index=True, width="stretch",
        disabled=["course", "name_ar", "credit_hours", "type", "timetable", "category", "offered",
                  "avg", "reason"],
        column_config={
            "register": st.column_config.CheckboxColumn("Register", width="small"),
            "course": st.column_config.TextColumn("Course", width="medium"),
            "name_ar": "Arabic name", "credit_hours": "Hours", "type": "Type",
            "category": "Category", "offered": "Offered in",
            "timetable": st.column_config.TextColumn(
                f"Level {st_.level} timetable", width="small",
                help=f"Scheduled for Level {st_.level} in the official {nt['term'].title()} timetable"),
            "avg": st.column_config.TextColumn("Usual grade", help="Average first-attempt grade of all students in this course"),
            "target_letter": st.column_config.SelectboxColumn("Target grade", options=letters, required=True),
            "reason": st.column_config.TextColumn("Why", width="large"),
        })
    if st.button("Reset to recommendation", icon=":material/restart_alt:"):
        st.session_state[f"reset_{sid}"] = version + 1
        st.rerun()

    chosen = table[edited.register.values].copy()
    chosen["target_letter"] = edited.target_letter[edited.register.values].values
    chosen["target"] = chosen.target_letter.map(bylaw.points)
    used = int(chosen.credit_hours.sum())
    expected = cgpa_effect(st_, chosen, adv.policy) if len(chosen) else st_.cgpa

    m1, m2, m3 = st.columns(3)
    m1.metric("Current CGPA", f"{st_.cgpa:.2f}")
    m2.metric("Expected CGPA with these grades", f"{expected:.2f}", f"{expected - st_.cgpa:+.3f}")
    m3.metric("Hours selected", f"{used} / {hours}")

    available = int(table.credit_hours.sum())
    if used > hi:
        st.error(f"{used} hours exceed the maximum of {hi} allowed this term.")
    elif used < lo and available >= lo:
        st.warning(f"The bylaw minimum is {lo} hours per term (Art. 8).")
    missing = table[(table.kind == "mandatory_retake") & ~table.course_code.isin(chosen.course_code)]
    if len(missing):
        st.warning("Failed courses must be retaken (Art. 15): " + ", ".join(missing.course_code))
    if st_.on_probation and expected >= bylaw.cfg["probation_cgpa"] and used <= hi:
        st.success("With these grades the student would leave academic probation.")

    # What grade is needed to reach a goal CGPA with the selected courses?
    if len(chosen):
        goal_default = float(min(4.0, max(2.0, round(st_.cgpa + 0.1, 1))))
        g1, g2 = st.columns([1, 3])
        goal = g1.number_input("Goal CGPA", 0.0, 4.0, goal_default, 0.05)
        need = None
        for cand_letter in reversed(letters):          # from F upwards
            trial = chosen.assign(target=bylaw.points(cand_letter))
            if cgpa_effect(st_, trial, adv.policy) >= goal - 1e-9:
                need = cand_letter
                break
        with g2:
            st.write("")
            if need:
                st.info(f"To reach a CGPA of **{goal:.2f}** with the selected courses, the student "
                        f"needs at least **{need}** in each of them.")
            else:
                st.info(f"A CGPA of {goal:.2f} cannot be reached this term with the selected courses, "
                        "even with A in all of them.")

        chosen["effect"] = [cgpa_effect(st_, chosen.iloc[[i]], adv.policy) - st_.cgpa
                            for i in range(len(chosen))]
        fig = px.bar(chosen.sort_values("effect"), x="effect", y="course_code", orientation="h",
                     color="type", text="target_letter",
                     title="Effect of each selected course on the CGPA (at its target grade)",
                     color_discrete_map={KIND_LABELS["mandatory_retake"]: ui.SERIES[1],
                                         KIND_LABELS["improvement_retake"]: ui.SERIES[3],
                                         KIND_LABELS["new"]: ui.SERIES[0],
                                         KIND_LABELS["extra_elective"]: ui.SERIES[2]})
        fig.add_vline(x=0, line_color=ui.MUTED, line_width=1)
        fig.update_traces(textposition="outside", cliponaxis=False)
        fig.update_xaxes(title="Change in CGPA", tickformat="+.3f")
        fig.update_yaxes(title=None)
        ui.show(fig, height=160 + 36 * len(chosen))
    st.caption("A retake replaces the old grade (adds points, no new GPA hours), so it usually raises "
               "the CGPA the most; a new course adds both points and hours, so it raises the CGPA only "
               "if its grade is above the current CGPA. The recommendation ticks mandatory retakes "
               "first, then the biggest CGPA gains, then mandatory courses and courses that open others.")

# ───────────────────────────── progress ─────────────────────────────
with prog_tab:
    prog = bylaw.requirements_progress(st_)
    for r in prog.itertuples():
        total = r.mandatory_total + r.elective_total
        done = r.mandatory_done + r.elective_done
        st.markdown(f"**{CATEGORY_NAMES[r.category]}** — {done} / {total} h "
                    f"(mandatory {r.mandatory_done}/{r.mandatory_total}, "
                    f"elective {r.elective_done}/{r.elective_total})")
        st.progress(min(done / total, 1.0) if total else 1.0)
        if r.mandatory_remaining:
            st.caption("Remaining mandatory: " + ", ".join(r.mandatory_remaining))

# ───────────────────────────── transcript ─────────────────────────────
with hist_tab:
    hist = history.sort_values("term_index")
    rows = []
    for (year, term), g in hist.groupby(["academic_year", "term"], sort=False):
        upto = hist[hist.term_index <= g.term_index.iloc[0]]
        rows.append({"term": f"{term.title()} {year}", "Term GPA": bylaw.term_gpa(g.to_dict("records")),
                     "CGPA": bylaw.cgpa(upto)[0]})
    if rows:
        long = pd.DataFrame(rows).melt(id_vars="term", var_name="measure", value_name="gpa")
        fig = px.line(long, x="term", y="gpa", color="measure", markers=True, title="GPA by term",
                      color_discrete_sequence=ui.SERIES)
        fig.update_traces(line_width=2, marker_size=8)
        fig.add_hline(y=2.0, line_dash="dot", line_color=ui.MUTED)
        fig.update_yaxes(range=[0, 4.1], title="GPA")
        fig.update_xaxes(title=None)
        ui.show(fig, height=320)
    st.dataframe(hist[["academic_year", "term", "course_code", "credit_hours", "attempt", "mark",
                       "letter", "points"]], hide_index=True, width="stretch")
