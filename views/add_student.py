"""Add a student who is not in the data — profile + full academic record — and see the
advisor's plan and the best case for them. Optionally save them to the data folder."""
import io
import math

import pandas as pd
import streamlit as st

from src import data_loader as dl
from src import ui
from src.advisor_panel import render
from src.bylaw import TERM_ORDER, term_key
from src.config import get_config

st.title("➕ Add Student")
nt = get_config()["next_term"]
st.caption("Enter a student who is not in the database with every course and grade they took. "
           f"The advisor then plans **{nt['term'].title()} {nt['year']}** for them and shows the "
           "best CGPA they can still reach. Nothing is saved unless you press **Save to database**.")

adv = ui.advisor()
bylaw = adv.bylaw
courses = ui.courses().set_index("course_code")
letters = [l for _, l, _ in sorted(bylaw.cfg["grade_scale"], key=lambda r: -r[0])]
course_label = {c: f"{c} — {r.name_en} ({int(r.credit_hours)} h)" for c, r in courses.iterrows()}
label_code = {v: k for k, v in course_label.items()}
next_key = term_key(nt["year"], nt["term"])
COLS = ["academic_year", "term", "course", "mark", "letter"]

# ───────────────────────────── 1. student profile ─────────────────────────────
st.subheader("1 · Student")
p = st.columns(4)
intake = p[0].number_input("Intake year", 2010, int(nt["year"][:4]), int(nt["year"][:4]) - 1, step=1)
sid = p[1].text_input("Student ID", f"S{intake}-N001", help="Must not exist in the data yet")
name = p[2].text_input("Name", "")
gender = p[3].selectbox("Gender", ["M", "F"])
q = st.columns(4)
major = q[0].selectbox("Major", ["Undeclared", *get_config()["majors"]],
                       help="Declared after 72 passed hours (bylaw R-03)")
status = q[1].selectbox("Status", ["ACTIVE", "GRADUATED", "DISMISSED", "WITHDRAWN"])
birth = q[2].date_input("Birth date", pd.Timestamp(year=int(intake) - 18, month=1, day=1),
                        min_value=pd.Timestamp(1970, 1, 1), max_value=pd.Timestamp.today())
hs = q[3].number_input("High-school %", 50.0, 100.0, 90.0, 0.1)
email = st.text_input("E-mail", f"{sid.lower()}@stud.example.edu")

# ───────────────────────────── 2. academic record ─────────────────────────────
st.subheader("2 · Academic record")
years = [f"{y}/{y + 1}" for y in range(int(intake), int(nt["year"][:4]) + 1)]
state = st.session_state
if "ns_rows" not in state:
    state.ns_rows = pd.DataFrame(columns=COLS)
    state.ns_version = 0


def set_rows(df: pd.DataFrame) -> None:
    state.ns_rows = df[COLS].reset_index(drop=True)
    state.ns_current = state.ns_rows
    state.ns_version += 1


def current_rows() -> pd.DataFrame:
    return state.get("ns_current", state.ns_rows)


# ───────────────────────────── validate + build ─────────────────────────────
def build(rows: pd.DataFrame) -> tuple[pd.DataFrame, list[str], list[str]]:
    errors, warnings, out = [], [], []
    for i, r in rows.reset_index(drop=True).iterrows():
        n = i + 1
        code = label_code.get(r.course, r.course if r.course in courses.index else None)
        if not isinstance(r.academic_year, str) or r.term not in TERM_ORDER:
            errors.append(f"Row {n}: choose the year and the term.")
            continue
        if code is None:
            errors.append(f"Row {n}: unknown course `{r.course}`.")
            continue
        mark = r.mark if pd.notna(r.mark) else math.nan
        if pd.notna(mark):
            letter = bylaw.letter(float(mark))
        elif isinstance(r.letter, str) and r.letter:
            letter = r.letter
        else:
            errors.append(f"Row {n} ({code}): enter a mark or a letter.")
            continue
        out.append({"course_code": code, "academic_year": r.academic_year, "term": r.term,
                    "mark": mark, "letter": letter,
                    "points": bylaw.points(letter) if letter != "W" else math.nan,
                    "credit_hours": bylaw.hours[code], "term_index": term_key(r.academic_year, r.term)})
    rec = pd.DataFrame(out, columns=["course_code", "academic_year", "term", "mark", "letter",
                                     "points", "credit_hours", "term_index"])
    if rec.empty:
        return rec.assign(attempt=[]), errors, warnings
    dup = rec[rec.duplicated(["course_code", "term_index"], keep=False)]
    for (c, y, t) in dup[["course_code", "academic_year", "term"]].drop_duplicates().itertuples(index=False):
        errors.append(f"{c} is entered twice in {t.title()} {y}.")
    if (rec.term_index >= next_key).any():
        errors.append(f"The record must end before {nt['term'].title()} {nt['year']} "
                      "(the term the advisor plans).")
    rec = rec.sort_values(["term_index", "course_code"]).reset_index(drop=True)
    rec["attempt"] = rec.groupby("course_code").cumcount() + 1
    # Bylaw checks are warnings: a real transcript is the truth even if it breaks a rule.
    m = None if major == "Undeclared" else major
    for ti, g in rec.groupby("term_index"):
        before = rec[rec.term_index < ti].to_dict("records")
        st_b = bylaw.state_from_records(sid, m, before)
        term = g.term.iloc[0]
        lo, hi = bylaw.allowed_hours(st_b, term)
        hrs = int(g.credit_hours.sum())
        label = f"{term.title()} {g.academic_year.iloc[0]}"
        if hrs > hi:
            warnings.append(f"{label}: {hrs} h registered, the bylaw allows at most {hi} h.")
        for c in g.course_code:
            missing = bylaw.prereqs(c, m) - st_b.passed
            if missing:
                warnings.append(f"{label}: {c} taken before passing {', '.join(sorted(missing))}.")
    return rec, errors, warnings



with st.expander("Quick fill: add a whole term from the official timetable", expanded=True):
    a = st.columns([1, 1, 1, 1, 1])
    qy = a[0].selectbox("Year", years, key="qf_year")
    qt = a[1].selectbox("Term", ["FALL", "SPRING"], key="qf_term")
    ql = a[2].selectbox("Level", [1, 2, 3, 4], key="qf_level")
    qg = a[3].selectbox("Grade for all", ["(empty)", *letters], index=letters.index("B") + 1,
                        key="qf_grade", help="You can change each course afterwards")
    full = st.checkbox("Only what a student registers: mandatory courses first, up to the "
                       "maximum load, prerequisites passed", value=True, key="qf_full")
    plan_courses = sorted(bylaw.timetable_courses(qt, ql))
    if full:
        done, _, _ = build(current_rows())
        before = done[done.term_index < term_key(qy, qt)].to_dict("records")
        same_term = set(done[done.term_index == term_key(qy, qt)].course_code)
        st_b = bylaw.state_from_records(sid, None if major == "Undeclared" else major, before)
        _, cap = bylaw.allowed_hours(st_b, qt)
        cap -= sum(bylaw.hours[c] for c in same_term)
        ok = [e for e in bylaw.eligible_list(st_b, qt) if e["course_code"] not in same_term
              and (e["course_code"] in plan_courses or e["kind"] == "mandatory_retake")]
        ok.sort(key=lambda e: (e["kind"] != "mandatory_retake", e["req_type"] != "R",
                               e["course_code"]))
        plan_courses, used = [], 0
        for e in ok:
            if used + e["credit_hours"] <= cap:
                plan_courses.append(e["course_code"]); used += e["credit_hours"]
    a[4].write("")
    if a[4].button(f"Add {len(plan_courses)} courses", disabled=not plan_courses, width="stretch"):
        add = pd.DataFrame({"academic_year": qy, "term": qt,
                            "course": [course_label[c] for c in plan_courses], "mark": math.nan,
                            "letter": None if qg == "(empty)" else qg})
        set_rows(pd.concat([current_rows(), add], ignore_index=True))
        st.rerun()
    if plan_courses:
        hrs = sum(bylaw.hours[c] for c in plan_courses)
        st.caption(f"Will add: {', '.join(plan_courses)} — {hrs} h. Edit or delete rows "
                   "afterwards (select the row, then the bin icon).")

with st.expander("Or upload the transcript as CSV"):
    st.caption("Columns: `academic_year, term, course_code, mark` (and optionally `letter`). "
               "Use `letter` alone for W or when only the letter is known.")
    up = st.file_uploader("Transcript CSV", type="csv", label_visibility="collapsed")
    if up is not None and st.button("Load file"):
        df = pd.read_csv(io.BytesIO(up.getvalue()))
        df["course"] = df.course_code.map(course_label).fillna(df.course_code)
        for c in ("mark", "letter"):
            if c not in df:
                df[c] = None
        set_rows(df)
        st.rerun()

edited = st.data_editor(
    state.ns_rows, key=f"ns_editor_{state.ns_version}", num_rows="dynamic", hide_index=True,
    width="stretch",
    column_config={
        "academic_year": st.column_config.SelectboxColumn("Year", options=years, required=True),
        "term": st.column_config.SelectboxColumn("Term", options=list(TERM_ORDER), required=True),
        "course": st.column_config.SelectboxColumn("Course", options=list(course_label.values()),
                                                   required=True, width="large"),
        "mark": st.column_config.NumberColumn("Mark (0-100)", min_value=0, max_value=100, step=1),
        "letter": st.column_config.SelectboxColumn(
            "Letter", options=[*letters, "W"],
            help="Filled from the mark when a mark is given; set it alone for W"),
    })
state.ns_current = edited
b1, b2 = st.columns([1, 5])
if b1.button("Clear record", icon=":material/delete:"):
    set_rows(pd.DataFrame(columns=COLS))
    state.pop("ns_current", None)
    st.rerun()


rec, errors, warnings = build(edited)
for e in errors:
    st.error(e)
if warnings:
    with st.expander(f"⚠️ {len(warnings)} bylaw warning(s) — the record is still accepted"):
        for w in warnings:
            st.write("• " + w)

if not rec.empty:
    terms = []
    for ti, g in rec.groupby("term_index"):
        upto = rec[rec.term_index <= ti]
        terms.append({"Term": f"{g.term.iloc[0].title()} {g.academic_year.iloc[0]}",
                      "Courses": len(g), "Hours": int(g.credit_hours.sum()),
                      "Term GPA": round(bylaw.term_gpa(g.to_dict("records")), 2),
                      "CGPA": round(bylaw.cgpa(upto)[0], 2)})
    st.dataframe(pd.DataFrame(terms), hide_index=True, width="stretch")

if errors:
    st.stop()
if rec.empty:
    st.info("Add the student's courses above (quick fill, CSV, or type rows) to see the analysis. "
            "A new first-year student with no record is analysed as well — press the button below.")
    if not st.toggle("Analyse with an empty record (new student)"):
        st.stop()

# ───────────────────────────── 4. analysis ─────────────────────────────
st.subheader("3 · Analysis")
student_major = None if major == "Undeclared" else major
st_ = adv.state_from_history(sid, student_major, rec)
if st_.passed_hours >= bylaw.cfg["major_declaration_hours"] and student_major is None:
    st.info(f"The student passed {st_.passed_hours} h: choose a major above to plan with the "
            "department's courses (bylaw R-03).")
render(adv, st_, rec, key=f"new_{sid}_{state.ns_version}")

# ───────────────────────────── 5. save ─────────────────────────────
st.divider()
exists = sid in set(ui.students().student_id)
if exists:
    st.warning(f"Student ID {sid} already exists in the data — change it to save.")
if st.button("Save to database", type="primary", icon=":material/save:", disabled=exists or not sid):
    student = {"student_id": sid, "name": name, "gender": gender,
               "birth_date": pd.Timestamp(birth).strftime("%Y-%m-%d"), "intake_year": int(intake),
               "major": student_major, "status": status, "email": email, "high_school_pct": hs}
    dl.add_student(student, rec)
    st.cache_data.clear()
    st.cache_resource.clear()
    st.success(f"Saved {sid} with {len(rec)} course records. They now appear in the Academic "
               "Advisor and in the analytics.")
