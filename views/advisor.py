import pandas as pd
import plotly.express as px
import streamlit as st

from src import ui
from src.advisor import evaluate
from src.config import get_config
from src.constants import CATEGORY_NAMES, KIND_LABELS

st.title("🎓 Academic Advisor")
nt = get_config()["next_term"]
st.caption(f"Recommends the courses most likely to raise the CGPA for **{nt['term'].title()} "
           f"{nt['year']}**, within the bylaw rules.")

adv = ui.advisor()
bylaw = adv.bylaw
summary = ui.student_summary()
active = summary[summary.status == "ACTIVE"].sort_values("student_id")

advise_tab, model_tab = st.tabs(["Advise a student", "Model & evaluation"])

with advise_tab:
    f1, f2, f3 = st.columns([1, 1, 2])
    only_prob = f1.toggle("Only students on probation", value=False)
    major = f2.selectbox("Major", ["All", "CS", "IS", "IT", "MM", "Undeclared"])
    pool = active[active.on_probation] if only_prob else active
    if major != "All":
        pool = pool[pool.major == major]
    if pool.empty:
        st.info("No students match these filters.")
        st.stop()
    labels = {r.student_id: f"{r.student_id} · {r.major} · CGPA {r.cgpa:.2f}" + (" · probation" if r.on_probation else "")
              for r in pool.itertuples()}
    # default: a student in the middle of the program (more choices to show)
    default = next((i for i, r in enumerate(pool.itertuples()) if 36 <= r.passed_hours < 108), 0)
    sid = f3.selectbox("Student", list(labels), index=default, format_func=labels.get)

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
        st.warning(f"On academic probation (CGPA < {bylaw.cfg['probation_cgpa']}): registration "
                   f"is limited to {hi} credit hours (bylaw Art. 17).")

    rec_tab, elig_tab, prog_tab, hist_tab = st.tabs(
        ["Recommended plan", "All eligible courses", "Degree progress", "Transcript"])

    with rec_tab:
        if lo == hi:
            hours = hi
            st.markdown(f"Credit hours for next term: **{hours}** (fixed by the bylaw)")
        else:
            hours = st.slider("Credit hours to register", lo, hi, hi,
                              help=f"Bylaw: between {lo} and {hi} hours this term.")
        rec = adv.recommend(sid, hours)
        if rec.plan.empty:
            if bylaw.is_graduated(st_):
                st.success("All degree requirements are complete — the student is ready to graduate.")
            else:
                st.info("No eligible courses for this term.")
        else:
            gain = rec.expected_cgpa - st_.cgpa
            m1, m2, m3 = st.columns(3)
            m1.metric("Current CGPA", f"{st_.cgpa:.2f}")
            m2.metric("Expected CGPA after this plan", f"{rec.expected_cgpa:.2f}", f"{gain:+.3f}")
            m3.metric("Hours in plan", f"{int(rec.plan.credit_hours.sum())} / {hours}")
            if st_.on_probation and rec.expected_cgpa >= bylaw.cfg["probation_cgpa"]:
                st.success("With this plan the student is expected to leave academic probation.")
            plan = rec.plan.assign(
                course=lambda d: d.course_code + " — " + d.name_en,
                type=lambda d: d.kind.map(KIND_LABELS),
                predicted_grade=lambda d: d.predicted.map(bylaw.letter_for_points),
                range=lambda d: d.low.map(bylaw.letter_for_points) + " … " + d.high.map(bylaw.letter_for_points))
            st.dataframe(
                plan[["course", "name_ar", "credit_hours", "type", "predicted_grade", "range",
                      "predicted", "gain", "reason"]],
                hide_index=True, width="stretch",
                column_config={
                    "course": st.column_config.TextColumn("Course", width="medium"),
                    "name_ar": "Arabic name", "credit_hours": "Hours", "type": "Type",
                    "predicted_grade": "Predicted", "range": "Likely range",
                    "predicted": st.column_config.NumberColumn("Points", format="%.2f"),
                    "gain": st.column_config.NumberColumn("CGPA effect", format="%+.3f",
                                                          help="Change in CGPA if only this course is added"),
                    "reason": st.column_config.TextColumn("Why", width="large")})
            fig = px.bar(plan.sort_values("gain"), x="gain", y="course_code", orientation="h",
                         color="type", title="Contribution of each course to the CGPA",
                         color_discrete_map={KIND_LABELS["mandatory_retake"]: ui.SERIES[1],
                                             KIND_LABELS["improvement_retake"]: ui.SERIES[3],
                                             KIND_LABELS["new"]: ui.SERIES[0],
                                             KIND_LABELS["extra_elective"]: ui.SERIES[2]})
            fig.add_vline(x=0, line_color=ui.MUTED, line_width=1)
            fig.update_xaxes(title="Change in CGPA", tickformat="+.3f")
            fig.update_yaxes(title=None)
            ui.show(fig, height=140 + 40 * len(plan))
            st.caption("A retake replaces the old grade (adds points, no new GPA hours); a new course "
                       "adds both points and hours. Mandatory courses and courses that unlock others get "
                       "a small priority so graduation is not delayed.")

    with elig_tab:
        cand = rec.candidates
        if cand.empty:
            st.info("No eligible courses.")
        else:
            view = cand.assign(type=cand.kind.map(KIND_LABELS),
                               category=cand.category.map(CATEGORY_NAMES),
                               in_plan=cand.course_code.isin(rec.plan.course_code))
            st.dataframe(view.sort_values("priority", ascending=False)[
                ["course_code", "name_en", "credit_hours", "category", "req_type", "type",
                 "predicted", "gain", "unlocks", "in_plan"]],
                hide_index=True, width="stretch",
                column_config={"predicted": st.column_config.NumberColumn(format="%.2f"),
                               "gain": st.column_config.NumberColumn("CGPA effect", format="%+.3f"),
                               "req_type": "R/E", "in_plan": "Recommended"})
            st.caption(f"{len(cand)} eligible courses after applying prerequisites, retake rules "
                       "and elective quotas.")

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

    with hist_tab:
        terms = []
        for (year, term), g in history.sort_values("term_index").groupby(["academic_year", "term"], sort=False):
            recs = g.to_dict("records")
            terms.append({"term": f"{term.title()} {year}", "hours": int(g.credit_hours.sum()),
                          "term_gpa": bylaw.term_gpa(recs)})
        tdf = pd.DataFrame(terms)
        if len(tdf):
            cum = []
            for i in range(len(tdf)):
                keys = history.sort_values("term_index").term_index.unique()[: i + 1]
                cum.append(bylaw.cgpa(history[history.term_index.isin(keys)])[0])
            tdf["cgpa"] = cum
            long = tdf.melt(id_vars="term", value_vars=["term_gpa", "cgpa"], var_name="measure",
                            value_name="gpa")
            long["measure"] = long.measure.map({"term_gpa": "Term GPA", "cgpa": "CGPA"})
            fig = px.line(long, x="term", y="gpa", color="measure", markers=True,
                          title="GPA by term", color_discrete_sequence=ui.SERIES)
            fig.update_traces(line_width=2, marker_size=8)
            fig.add_hline(y=2.0, line_dash="dot", line_color=ui.MUTED)
            fig.update_yaxes(range=[0, 4.1], title="GPA")
            fig.update_xaxes(title=None)
            ui.show(fig, height=320)
        st.dataframe(history.sort_values("term_index")[
            ["academic_year", "term", "course_code", "credit_hours", "attempt", "mark", "letter", "points"]],
            hide_index=True, width="stretch")

with model_tab:
    bundle = adv.predictor.bundle
    st.markdown("#### Grade prediction — Random Forest vs. baselines")
    st.caption(f"Trained on {bundle['n_train']:,} enrollments; tested on {bundle['n_test']:,} "
               "enrollments of students never seen in training. Lower MAE / RMSE is better.")
    met = pd.DataFrame(bundle["metrics"]).T.reset_index().rename(columns={"index": "model"})
    a, b = st.columns(2)
    with a:
        st.dataframe(met.round(3), hide_index=True, width="stretch")
        fig = ui.bar(met, x="model", y="MAE", title="Mean absolute error (grade points)", height=300)
        fig.update_xaxes(title=None)
        st.plotly_chart(fig, width="stretch")
    with b:
        imp = pd.Series(bundle["importance"]).sort_values().reset_index()
        imp.columns = ["feature", "importance"]
        fig = ui.bar(imp, x="importance", y="feature", orientation="h",
                     title="Feature importance", height=420)
        fig.update_yaxes(title=None)
        st.plotly_chart(fig, width="stretch")

    st.markdown("#### Advisor evaluation — recommended plan vs. naive plan")
    st.caption("Naive plan = retakes first, then the lowest-level mandatory courses (what a student "
               "might pick alone). Expected CGPA uses the model's predictions.")
    if st.button("Run evaluation on 200 active students"):
        with st.spinner("Evaluating…"):
            st.session_state.adv_eval = evaluate(adv, 200)
    ev = st.session_state.get("adv_eval")
    if ev is not None and len(ev):
        e = st.columns(4)
        e[0].metric("Mean expected CGPA (recommended)", f"{ev.recommended.mean():.3f}")
        e[1].metric("Mean expected CGPA (naive)", f"{ev.naive.mean():.3f}")
        e[2].metric("Plans within allowed hours", f"{(ev.hours <= ev.max_hours).mean():.0%}")
        prob = ev[ev.on_probation]
        if len(prob):
            e[3].metric("Probation students expected to exit",
                        f"{(prob.recommended >= 2).sum()} / {len(prob)}",
                        f"naive: {(prob.naive >= 2).sum()}", delta_color="off")
        long = ev.melt(value_vars=["recommended", "naive"], var_name="plan", value_name="gain_vs_current")
        long["gain_vs_current"] = pd.concat([ev.recommended - ev.current, ev.naive - ev.current]).values
        fig = px.box(long, x="plan", y="gain_vs_current", color="plan",
                     title="Expected change in CGPA per student", color_discrete_sequence=ui.SERIES)
        fig.update_yaxes(title="Expected CGPA − current CGPA")
        ui.show(fig, legend=False)
