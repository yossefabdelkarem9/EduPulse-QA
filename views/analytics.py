import pandas as pd
import plotly.express as px
import streamlit as st

from src import data_loader as dl
from src import mining as m
from src import ui
from src.config import data_dir

st.title("📊 Performance Analytics")
st.caption("Patterns in student performance and course-taking sequences.")

summary = ui.student_summary()
enr_all = ui.enrollments()

f1, f2, f3 = st.columns(3)
majors = f1.multiselect("Major", ["CS", "IS", "IT", "MM", "Undeclared"], placeholder="All majors")
intakes = f2.multiselect("Intake year", sorted(summary.intake_year.unique()), placeholder="All years")
status = f3.multiselect("Status", ["ACTIVE", "GRADUATED", "DISMISSED"], placeholder="All")
sel = summary
if majors:
    sel = sel[sel.major.isin(majors)]
if intakes:
    sel = sel[sel.intake_year.isin(intakes)]
if status:
    sel = sel[sel.status.isin(status)]
ids = tuple(sorted(sel.student_id))
enr = enr_all[enr_all.student_id.isin(ids)]
if len(ids) < 30:
    st.warning("Fewer than 30 students match these filters — widen them to see reliable patterns.")
    st.stop()

over, clus, rules_tab, seq_tab, pre_tab = st.tabs(
    ["Overview", "Student clusters (K-Means)", "Association rules (Apriori)",
     "Course sequences (PrefixSpan)", "Courses & prerequisites"])


@st.cache_data(show_spinner=False)
def _enr(ids):
    return enr_all[enr_all.student_id.isin(ids)]


# ───────────────────────────── overview ─────────────────────────────
with over:
    graded = enr[enr.points.notna()]
    c = st.columns(4)
    c[0].metric("Students", f"{len(sel):,}")
    c[1].metric("Average CGPA", f"{sel.cgpa.mean():.2f}")
    act = sel[sel.status == "ACTIVE"]
    c[2].metric("On probation (active)", f"{act.on_probation.mean():.1%}" if len(act) else "—")
    c[3].metric("Course pass rate", f"{(graded.points >= 1.0).mean():.1%}")

    a, b = st.columns(2)
    with a:
        order = ["A", "A-", "B+", "B", "B-", "C+", "C", "C-", "D+", "D", "F", "W"]
        dist = enr.letter.value_counts().reindex(order, fill_value=0).reset_index()
        dist.columns = ["grade", "count"]
        fig = ui.bar(dist, x="grade", y="count", title="Grade distribution (all attempts)")
        fig.update_yaxes(title="Enrollments")
        st.plotly_chart(fig, width="stretch")
    with b:
        fig = px.box(sel, x="major", y="cgpa", color="major", title="CGPA by major",
                     color_discrete_map=ui.MAJOR_COLORS,
                     category_orders={"major": ["CS", "IS", "IT", "MM", "Undeclared"]})
        fig.add_hline(y=2.0, line_dash="dot", line_color=ui.MUTED)
        ui.show(fig, legend=False)
    trend = sel.groupby(["intake_year", "status"]).size().reset_index(name="students")
    fig = px.bar(trend, x="intake_year", y="students", color="status", title="Student status by intake year",
                 color_discrete_map={"GRADUATED": ui.SERIES[2], "ACTIVE": ui.SERIES[0],
                                     "DISMISSED": ui.SERIES[7]})
    fig.update_xaxes(title="Intake year", dtick=1)
    ui.show(fig)

# ───────────────────────────── clustering ─────────────────────────────
with clus:
    @st.cache_data(show_spinner="Clustering students…")
    def _features(ids):
        return m.student_features(_enr(ids))

    @st.cache_data(show_spinner=False)
    def _k_scan(ids):
        f = _features(ids)
        return m.choose_k(m.StandardScaler().fit_transform(f[m.FEATURES]))

    feats = _features(ids)
    st.markdown("**Features** (standardized): CGPA, math strength and programming strength "
                "(area average minus own CGPA), failed courses, average load.")
    scan = _k_scan(ids)
    a, b = st.columns(2)
    with a:
        fig = px.line(scan, x="k", y="inertia", markers=True, title="Elbow method (inertia)")
        fig.update_traces(line_width=2, marker_size=8)
        ui.show(fig, height=280, legend=False)
    with b:
        fig = px.line(scan, x="k", y="silhouette", markers=True, title="Silhouette score",
                      color_discrete_sequence=[ui.SERIES[1]])
        fig.update_traces(line_width=2, marker_size=8)
        ui.show(fig, height=280, legend=False)
    k = st.slider("Number of clusters (k)", 2, 8, 5)
    res = m.cluster_students(feats, k)
    m1, m2, m3 = st.columns(3)
    m1.metric("Silhouette", f"{res['silhouette']:.3f}")
    m2.metric("PCA variance shown", f"{res['explained_variance'].sum():.0%}")
    truth_path = data_dir() / "ground_truth.csv"
    if truth_path.exists():
        ari = m.compare_with_truth(res["labels"], pd.read_csv(truth_path))
        m3.metric("Agreement with planted profiles (ARI)", f"{ari:.2f}",
                  help="Synthetic data only: Adjusted Rand Index vs. the hidden student profiles.")
    names = list(res["profile"].index)
    cmap = {n: ui.SERIES[i % len(ui.SERIES)] for i, n in enumerate(sorted(names))}
    fig = px.scatter(res["points"].reset_index(), x="pc1", y="pc2", color="cluster",
                     hover_name="student_id", title="Students in 2-D (PCA)", color_discrete_map=cmap)
    fig.update_traces(marker=dict(size=8, opacity=0.75, line=dict(width=1, color="white")))
    ui.show(fig, height=440)
    prof = res["profile"].round(2).sort_values("cgpa", ascending=False)
    st.markdown("**Cluster profiles** (averages)")
    st.dataframe(prof, width="stretch")

# ───────────────────────────── association rules ─────────────────────────────
with rules_tab:
    st.markdown("Each student is a **transaction**; items are course outcomes: "
                "`COURSE=High` (≥ B+), `COURSE=Mid` (C … B), `COURSE=Low` (< C).")
    r1, r2, r3, r4 = st.columns(4)
    sup = r1.slider("Min support", 0.03, 0.30, 0.08, 0.01)
    conf = r2.slider("Min confidence", 0.3, 1.0, 0.6, 0.05)
    lift = r3.slider("Min lift", 1.0, 4.0, 1.2, 0.1)
    only_low = r4.toggle("Early-warning rules only (→ Low)", value=True)

    @st.cache_data(show_spinner="Running Apriori…")
    def _apriori(ids, sup):
        tr = m.outcome_transactions(_enr(ids))
        return m.apriori(tr, sup, 3), len(tr)

    freq, n_tr = _apriori(ids, sup)
    rules = m.association_rules(freq, conf, lift)
    if only_low:
        rules = rules[rules.consequent.str.endswith("=Low")]
    st.caption(f"{n_tr} transactions · {len(freq):,} frequent itemsets · {len(rules):,} rules")
    st.dataframe(rules.head(200), hide_index=True, width="stretch",
                 column_config={"support": st.column_config.NumberColumn(format="%.3f"),
                                "confidence": st.column_config.ProgressColumn(min_value=0, max_value=1, format="%.2f"),
                                "lift": st.column_config.NumberColumn(format="%.2f")})
    if len(rules):
        top = rules.iloc[0]
        st.success(f"**Insight:** students with **{top.antecedent}** have **{top.confidence:.0%}** "
                   f"chance of **{top.consequent}** — {top.lift:.1f}× more than average. "
                   "Advisors can use such rules as early warnings.")

# ───────────────────────────── sequences ─────────────────────────────
with seq_tab:
    st.markdown("A **sequence** is the ordered list of terms of a student; a pattern "
                "`A → B` means A was taken in an earlier term than B. "
                "Retakes appear as separate items. Patterns are mined separately for the "
                "**top 25%** and **bottom 25%** students by CGPA and compared.")
    default_focus = ["IT101", "CS141", "CS241", "CS211", "MATH101", "MATH102", "CS201",
                     "IS201", "IS212", "IT251", "IT351", "PHYS101", "PHYS102", "CE221"]
    codes = ui.courses().course_code.tolist()
    focus = st.multiselect("Courses to analyse", codes, default=[c for c in default_focus if c in codes],
                           format_func=ui.course_label)
    s1, s2 = st.columns(2)
    msup = s1.slider("Min support (within each group)", 0.05, 0.5, 0.15, 0.01)
    mlen = s2.slider("Max pattern length", 2, 4, 3)

    @st.cache_data(show_spinner="Running PrefixSpan…")
    def _seq(ids, focus, msup, mlen):
        e = _enr(ids)
        seqs = m.course_sequences(e, list(focus))
        best = m.best_attempts(e)
        cg = (best.points * best.credit_hours).groupby(best.student_id).sum() / \
            best.groupby("student_id").credit_hours.sum()
        return m.compare_sequence_groups(seqs, cg, msup, mlen)

    if focus:
        cmp = _seq(ids, tuple(focus), msup, mlen)
        low = cmp.head(10).iloc[::-1]
        high = cmp.tail(10)
        a, b = st.columns(2)
        for col, data, title in [(a, low, "Typical of LOW-CGPA students"),
                                 (b, high, "Typical of HIGH-CGPA students")]:
            with col:
                long = data.melt(id_vars="pattern", value_vars=["support_high", "support_low"],
                                 var_name="group", value_name="support")
                long["group"] = long.group.map({"support_high": "Top 25%", "support_low": "Bottom 25%"})
                fig = px.bar(long, x="support", y="pattern", color="group", barmode="group",
                             orientation="h", title=title,
                             color_discrete_map={"Top 25%": ui.SERIES[0], "Bottom 25%": ui.SERIES[1]})
                fig.update_yaxes(title=None)
                fig.update_xaxes(title="Support", tickformat=".0%")
                ui.show(fig, height=460)
        st.dataframe(cmp, hide_index=True, width="stretch")

# ───────────────────────────── courses & prerequisites ─────────────────────────────
with pre_tab:
    diff = m.course_difficulty(enr, ui.courses(), min_students=30)
    hardest = diff.head(15).iloc[::-1]
    fig = px.bar(hardest, x="avg_points", y="course_code", orientation="h",
                 hover_data=["name_en", "fail_rate", "students"],
                 title="15 most difficult courses (lowest average on first attempt)",
                 color_discrete_sequence=[ui.SERIES[0]])
    fig.update_xaxes(title="Average grade points")
    fig.update_yaxes(title=None)
    ui.show(fig, height=460, legend=False)

    @st.cache_data(show_spinner="Measuring prerequisite impact…")
    def _impact(ids):
        return m.prerequisite_impact(_enr(ids), dl.load_prerequisites())

    impact = _impact(ids)
    st.markdown("#### Prerequisite impact")
    st.caption("Correlation between the grade in a prerequisite and the first-attempt grade in "
               "the course that requires it; fail rate when the prerequisite was weak (< C) vs. strong (≥ B).")
    st.dataframe(impact, hide_index=True, width="stretch",
                 column_config={c: st.column_config.NumberColumn(format="%.2f") for c in
                                ["correlation", "fail_rate_weak_prereq", "fail_rate_strong_prereq"]})
    if len(impact):
        pair = st.selectbox("Inspect a pair", impact.index,
                            format_func=lambda i: f"{impact.loc[i, 'prerequisite']} → {impact.loc[i, 'course']}")
        pre, course = impact.loc[pair, "prerequisite"], impact.loc[pair, "course"]
        best = m.best_attempts(enr).set_index(["student_id", "course_code"]).points
        tgt = enr[(enr.course_code == course) & (enr.attempt == 1) & enr.points.notna()]
        pts = best.reindex(list(zip(tgt.student_id, [pre] * len(tgt)))).to_numpy()
        df = pd.DataFrame({"prereq": pts, "course": tgt.points.to_numpy()}).dropna()
        df["prerequisite grade"] = pd.cut(df.prereq, [-0.1, 1.99, 2.99, 4.0],
                                          labels=["Weak (< C)", "Medium (C … B-)", "Strong (≥ B)"])
        fig = px.box(df, x="prerequisite grade", y="course", color="prerequisite grade",
                     title=f"{course} grade by {pre} grade", color_discrete_sequence=ui.SERIES,
                     category_orders={"prerequisite grade": ["Weak (< C)", "Medium (C … B-)", "Strong (≥ B)"]})
        fig.update_yaxes(title=f"{course} grade points")
        ui.show(fig, legend=False)
