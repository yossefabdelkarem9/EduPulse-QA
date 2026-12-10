"""Synthetic data generator built on the real bylaw structure.

Creates, in the data folder:
    students.csv, enrollments.csv, surveys.csv, documents.csv + documents/*.txt
    ground_truth.csv  hidden student profile (used ONLY to validate the mining results)

The data is not random noise: grades follow a model with known ("planted") effects —
student profiles, math/programming aptitude, course difficulty, prerequisite grades and
study load. The analytics module must rediscover these patterns (see ground_truth.md).
Registration is simulated term by term with the same rules engine the advisor uses, so
every record respects the bylaw.

Usage:  python -m src.generate_data [--students 1000] [--seed 42]
"""
from __future__ import annotations

import argparse
import shutil
from pathlib import Path

import numpy as np
import pandas as pd

from src import import_bylaw
from src.bylaw import Bylaw, term_key
from src.config import data_dir, get_config
from src.constants import SURVEY_QUESTIONS
from src.synthetic_documents import generate_documents

# Student profiles (planted clusters): (share, ability, math, programming)
PROFILES = {
    "High achiever":            (0.18, 1.3, 0.3, 0.3),
    "Strong programmer":        (0.22, 0.3, -0.6, 1.3),
    "Strong in math":           (0.18, 0.3, 1.3, -0.5),
    "Average":                  (0.24, 0.0, 0.0, 0.0),
    "Struggling":               (0.16, -1.0, -0.3, -0.3),
}

MATH_HEAVY = {"CS201", "CS301", "CS302", "CS311", "CS342", "CS431", "CS462", "CS463", "CS472",
              "EE201", "IS414"}
HARD = {"MATH102": 0.9, "MATH201": 0.7, "PHYS102": 0.6, "CS211": 0.8, "CS311": 0.9,
        "CS342": 0.8, "CS441": 0.9, "CE221": 0.5, "IT351": 0.5, "CS201": 0.6}

# Synthetic names (first name + father + family), no real people.
MALE_NAMES = ["أحمد", "محمد", "محمود", "مصطفى", "يوسف", "عمر", "علي", "حسن", "خالد", "كريم",
              "إبراهيم", "عبدالرحمن", "مازن", "زياد", "سيف", "طارق", "ياسين", "هشام"]
FEMALE_NAMES = ["مريم", "سارة", "نور", "آية", "منة", "هاجر", "سلمى", "ندى", "ريم", "فاطمة",
                "دينا", "إسراء", "شهد", "ملك", "جنى", "رحمة", "يارا", "حبيبة"]
FAMILY_NAMES = ["عبدالكريم", "السيد", "حسين", "عبدالله", "عثمان", "النجار", "الشافعي", "رمضان",
                "سليمان", "فتحي", "جابر", "عبدالعزيز", "منصور", "الصاوي", "شعبان", "بدوي"]

POS_COMMENTS = ["Excellent instructor, very clear explanations", "Great course, practical examples",
                "المحاضرات ممتازة والشرح واضح", "Labs were really helpful", "مادة مفيدة جدا",
                "Well organized and fair exams"]
NEG_COMMENTS = ["Too much content for the time available", "Exams were harder than the lectures",
                "الامتحان كان صعب جدا مقارنة بالشرح", "Need more lab sessions",
                "المادة محتاجة امثلة عملية اكتر", "Slides were not enough to study from"]


def course_attributes(courses: pd.DataFrame, req: pd.DataFrame, rng) -> pd.DataFrame:
    """Difficulty and skill profile of every course."""
    project = set(req[req.category == "PROJECT"].course_code)
    rows = []
    for c in courses.itertuples():
        if c.dept in ("MATH", "PHYS", "EE"):
            w_math, w_prog = 1.0, 0.0
        elif c.dept == "HUM":
            w_math, w_prog = 0.0, 0.0
        elif c.course_code in MATH_HEAVY:
            w_math, w_prog = 0.8, 0.4
        else:
            w_math, w_prog = 0.25, 0.75
        diff = {1: 0.1, 2: 0.4, 3: 0.5, 4: 0.5}[c.level]
        if c.dept == "HUM":
            diff -= 0.7
        if c.course_code in project:
            diff -= 0.8
        diff += HARD.get(c.course_code, 0.0) + rng.normal(0, 0.15)
        rows.append({"course_code": c.course_code, "difficulty": diff, "w_math": w_math,
                     "w_prog": w_prog})
    return pd.DataFrame(rows).set_index("course_code")


def fill_hours(options: list[dict], capacity: int) -> list[dict]:
    """Subset of `options` with the most credit hours <= capacity; among equally full
    subsets, the one with the highest total preference (`_score`). Greedy picking leaves
    gaps (e.g. 16 of 18 h when only 3-hour courses remain), this fills the load exactly
    whenever the eligible courses allow it."""
    if capacity <= 0:
        return []
    best = {0: (0.0, [])}                      # hours -> (score, chosen indexes)
    for i, e in enumerate(sorted(options, key=lambda e: -e["_score"])):
        h = int(e["credit_hours"])
        for used, (score, idx) in sorted(best.items(), reverse=True):
            total = used + h
            if total <= capacity and (total not in best or best[total][0] < score + e["_score"]):
                best[total] = (score + e["_score"], idx + [e])
    return best[max(best)][1]


def term_sequence(first_year: int, last_year: str, last_term: str) -> list[tuple[str, str]]:
    terms, end = [], term_key(last_year, last_term)
    y = first_year
    while True:
        for t in ("FALL", "SPRING", "SUMMER"):
            year = f"{y}/{y + 1}"
            if term_key(year, t) > end:
                return terms
            terms.append((year, t))
        y += 1


class Simulator:
    def __init__(self, bylaw: Bylaw, attrs: pd.DataFrame, rng, cfg: dict):
        self.b, self.attrs, self.rng, self.cfg = bylaw, attrs, rng, cfg

    def choose_major(self, s) -> str:
        scores = np.array([1.1 * s["prog"] + 0.4 * s["math"],      # CS
                           0.5 * s["ability"] + 0.2,               # IS
                           0.6 * s["prog"] + 0.3 * s["math"],      # IT
                           0.3 * s["prog"] - 0.2 * s["math"]])     # MM
        p = np.exp((scores + self.rng.normal(0, 0.4, 4)) / 0.6)
        return ["CS", "IS", "IT", "MM"][self.rng.choice(4, p=p / p.sum())]

    def mark(self, s, course, major, best, load, retake) -> int:
        a = self.attrs.loc[course]
        pre = [best[p] for p in self.b.prereqs(course, major) if p in best]
        pre_effect = 5.0 * (np.mean(pre) - 2.7) if pre else 0.0
        m = (73 + 9 * s["ability"] + 7 * (a.w_math * s["math"] + a.w_prog * s["prog"])
             - 10 * a.difficulty + pre_effect + 2.5 * s["diligence"]
             - (3.0 if load >= 18 else 0.0) + (6.0 if retake else 0.0)
             + self.rng.normal(0, 10))
        # Barred from / absent at the final exam (R-25): only coursework counts -> usually F
        p_absent = 0.025 + (0.04 if s["diligence"] < -0.5 else 0.0)
        if self.rng.random() < p_absent:
            m = 0.5 * m * self.rng.uniform(0.6, 1.0)
        return int(np.clip(round(m), 0, 100))

    def pick_courses(self, s, st, eligible, max_hours, target) -> list[dict]:
        """Failed courses first (R-30), maybe some improvement retakes (R-31), then fill the
        remaining hours as close to `target` as the eligible courses allow."""
        chosen, hours = [], 0
        for e in [e for e in eligible if e["kind"] == "mandatory_retake"]:
            if hours + e["credit_hours"] <= max_hours:
                chosen.append(e); hours += e["credit_hours"]
        improve = sorted([e for e in eligible if e["kind"] == "improvement_retake"],
                         key=lambda e: e["prev_points"])
        if improve and self.rng.random() < (0.8 if st.on_probation else 0.4):
            for e in improve[: self.rng.integers(1, 3)]:
                if hours + e["credit_hours"] <= max_hours:
                    chosen.append(e); hours += e["credit_hours"]
        new = [e for e in eligible if e["kind"] in ("new", "extra_elective")]
        for e in new:   # preference: lower level, mandatory, matching aptitude, noise
            a = self.attrs.loc[e["course_code"]]
            level = self.b.course_info[e["course_code"]]["level"]
            e["_score"] = (-1.2 * level + (1.5 if e["req_type"] == "R" or e["needed_prereq"] else 0.0)
                           + (3.0 if e["in_timetable"] else 0.0)      # follow the level timetable
                           + 0.6 * (a.w_math * s["math"] + a.w_prog * s["prog"])
                           + self.rng.normal(0, 0.7))
        # Remaining improvement retakes are a last resort to complete the load.
        for e in improve:
            if e not in chosen:
                e["_score"] = -8.0
                new.append(e)
        chosen += fill_hours(new, target - hours)
        return chosen

    def term_target(self, lo: int, hi: int) -> int:
        """Almost every student registers the maximum load (18 h, or 12 h on probation);
        a small share registers a lighter load."""
        if self.rng.random() < self.cfg["synthetic"].get("full_load_share", 0.98):
            return hi
        return int(self.rng.integers(lo, hi))

    def run_student(self, sid, s, terms) -> tuple[list[dict], str | None, str]:
        records, major, status = [], None, "ACTIVE"
        intended = self.choose_major(s)        # the department the student leans towards
        probation_streak = 0
        for year, term in terms:
            st = self.b.state_from_records(sid, major, records)
            if major is None and st.passed_hours >= self.b.cfg["major_declaration_hours"]:
                major = intended                                                # R-03
                st = self.b.state_from_records(sid, major, records)
            lo, hi = self.b.allowed_hours(st, term)
            if term == "SUMMER":
                p_summer = 0.6 if st.failed else 0.2
                if self.rng.random() > p_summer:
                    continue
                target = hi
            else:
                target = hi if st.on_probation else self.term_target(lo, hi)
            eligible = self.b.eligible_list(st, term)
            if major is None and sum(e["credit_hours"] for e in eligible) < target:
                # Before declaring (R-03) the common courses can run out: students then take
                # courses of the department they intend to join, as they do in practice.
                st_dept = self.b.state_from_records(sid, intended, records)
                have = {e["course_code"] for e in eligible}
                eligible += [e for e in self.b.eligible_list(st_dept, term)
                             if e["course_code"] not in have and e["kind"] == "new"]
            chosen = self.pick_courses(s, st, eligible, hi, target)
            if not chosen:
                continue
            load = sum(e["credit_hours"] for e in chosen)
            attempts = {}
            for r in records:
                attempts[r["course_code"]] = attempts.get(r["course_code"], 0) + 1
            for e in chosen:
                c = e["course_code"]
                rec = {"student_id": sid, "course_code": c, "academic_year": year, "term": term,
                       "attempt": attempts.get(c, 0) + 1, "credit_hours": e["credit_hours"],
                       "term_index": term_key(year, term)}
                if term != "SUMMER" and e["kind"] == "new" and self.rng.random() < 0.02:
                    rec.update(mark=np.nan, letter="W", points=np.nan)          # R-14
                else:
                    m = self.mark(s, c, major, st.best_points, load, e["kind"] != "new")
                    letter = self.b.letter(m)
                    rec.update(mark=m, letter=letter, points=self.b.points(letter))
                records.append(rec)
            st = self.b.state_from_records(sid, major, records)
            if self.b.is_graduated(st):            # graduation rounds: Jan / Jun / Sep
                status = "GRADUATED"
                break
            if term == "SUMMER":
                continue                           # probation is not assessed in summer (R-15)
            probation_streak = probation_streak + 1 if st.on_probation else 0
            if probation_streak > 3:                                            # R-34
                status = "DISMISSED"
                break
        return records, major, status


def generate(out_dir: Path | None = None, n_students: int | None = None, seed: int | None = None):
    cfg = get_config()
    syn = cfg["synthetic"]
    out = out_dir or data_dir()
    n_students = n_students or syn["students"]
    rng = np.random.default_rng(seed if seed is not None else syn["seed"])

    import_bylaw.run(out)
    courses = pd.read_csv(out / "courses.csv")
    req = pd.read_csv(out / "requirements.csv")
    pre = pd.read_csv(out / "prerequisites.csv")
    plan = pd.read_csv(out / "study_plan.csv")
    bylaw = Bylaw(courses, req, pre, cfg["bylaw"], study_plan=plan)
    attrs = course_attributes(courses, req, rng)
    sim = Simulator(bylaw, attrs, rng, cfg)

    names = list(PROFILES)
    shares = np.array([PROFILES[n][0] for n in names])
    intakes = list(range(syn["first_intake"], syn["last_intake"] + 1))
    last = syn["last_simulated"]

    students, enrollments, truth = [], [], []
    for i in range(n_students):
        intake = intakes[i % len(intakes)]
        sid = f"S{intake}-{i:04d}"
        profile = names[rng.choice(len(names), p=shares / shares.sum())]
        _, ab, ma, pr = PROFILES[profile]
        s = {"ability": ab + rng.normal(0, 0.5), "math": ma + rng.normal(0, 0.5),
             "prog": pr + rng.normal(0, 0.5), "diligence": rng.normal(0, 0.7)}
        terms = term_sequence(intake, last["year"], last["term"])
        records, major, status = sim.run_student(sid, s, terms)
        enrollments.extend(records)
        students.append(synthetic_profile(sid, intake, major, status, rng, s["ability"]))
        truth.append({"student_id": sid, "profile": profile})
        if (i + 1) % 200 == 0:
            print(f"  simulated {i + 1}/{n_students} students")

    enr = pd.DataFrame(enrollments)
    enr_cols = ["student_id", "course_code", "academic_year", "term", "attempt", "mark",
                "letter", "points"]
    pd.DataFrame(students).to_csv(out / "students.csv", index=False)
    enr[enr_cols].to_csv(out / "enrollments.csv", index=False)
    pd.DataFrame(truth).to_csv(out / "ground_truth.csv", index=False)

    surveys = generate_surveys(enr, rng)
    surveys.to_csv(out / "surveys.csv", index=False)

    doc_dir = out / "documents"
    if doc_dir.exists():
        shutil.rmtree(doc_dir)
    docs = generate_documents(courses, pre, enr, surveys, doc_dir, rng, syn["documents"])
    docs.to_csv(out / "documents.csv", index=False)
    print(f"Done: {len(students)} students, {len(enr)} enrollments, {len(surveys)} survey "
          f"responses, {len(docs)} documents -> {out}")
    return out


def synthetic_profile(sid: str, intake: int, major, status: str, rng, ability: float = 0.0) -> dict:
    """One students.csv row with every column of the schema (see src/schema.py)."""
    gender = str(rng.choice(["M", "F"]))
    first = rng.choice(MALE_NAMES if gender == "M" else FEMALE_NAMES)
    name = f"{first} {rng.choice(MALE_NAMES)} {rng.choice(FAMILY_NAMES)}"
    birth = pd.Timestamp(year=intake - 18, month=1, day=1) + pd.Timedelta(days=int(rng.integers(0, 365)))
    return {"student_id": sid, "name": name, "gender": gender,
            "birth_date": birth.strftime("%Y-%m-%d"), "intake_year": intake, "major": major,
            "status": status, "email": f"{sid.lower()}@stud.example.edu",
            "high_school_pct": round(float(np.clip(rng.normal(90 + 3 * ability, 3.5), 75, 100)), 1)}


def generate_surveys(enr: pd.DataFrame, rng) -> pd.DataFrame:
    """Anonymous course-evaluation responses (Likert 1-5), linked to course offerings only."""
    rows = []
    graded = enr[enr.points.notna()]
    effect = {c: rng.normal(0, 0.35) for c in enr.course_code.unique()}  # instructor/course effect
    for (course, year, term), g in graded.groupby(["course_code", "academic_year", "term"]):
        if len(g) < 5:
            continue
        n = min(25, max(3, int(len(g) * rng.uniform(0.3, 0.6))))
        base = 3.6 + 0.45 * (g.points.mean() - 2.6) + effect[course]
        for _ in range(n):
            person = rng.normal(0, 0.5)
            answers = np.clip(np.round(base + person + rng.normal(0, 0.6, len(SURVEY_QUESTIONS))), 1, 5)
            row = {"course_code": course, "academic_year": year, "term": term}
            row.update({f"q{k + 1}": int(v) for k, v in enumerate(answers)})
            comment = ""
            if rng.random() < 0.3:
                pool = POS_COMMENTS if answers.mean() >= 3.5 else NEG_COMMENTS
                comment = pool[rng.integers(len(pool))]
            row["comment"] = comment
            rows.append(row)
    return pd.DataFrame(rows)


def main():
    parser = argparse.ArgumentParser(description="Generate EduPulse QA synthetic data")
    parser.add_argument("--students", type=int, default=None)
    parser.add_argument("--seed", type=int, default=None)
    args = parser.parse_args()
    generate(n_students=args.students, seed=args.seed)


if __name__ == "__main__":
    main()
