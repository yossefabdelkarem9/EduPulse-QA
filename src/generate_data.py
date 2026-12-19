"""Synthetic demo data built on the real bylaw structure (courses, plans, prerequisites).

    python -m src.generate_data

Writes students.csv, enrollments.csv, surveys.csv and documents.csv to data_dir.
Registration uses the same bylaw rules as the advisor, so every record is legal.
Grades follow a simple model with patterns planted on purpose, so the analytics page
has something real to discover:
  * four student profiles (strong, math-oriented, programming-oriented, struggling)
  * math aptitude drives MATH/PHYS/EE grades; programming aptitude drives CS/IS/IT/MM grades
  * a weak prerequisite grade lowers the grade of the next course
"""
import numpy as np
import pandas as pd

from src import data
from src.data import CONFIG, DATA_DIR
from src.rules import Catalog, allowed_hours, elective_hours_done, eligible_courses, letter_of, study_plan, \
    POINTS, requirements_done, student_status

# profile: (share, ability, math aptitude, programming aptitude)
PROFILES = {"Strong": (0.25, 1.2, 0.3, 0.3), "Math-oriented": (0.25, 0.2, 1.2, -0.6),
            "Programming-oriented": (0.30, 0.2, -0.6, 1.2), "Struggling": (0.20, -1.2, -0.3, -0.3)}
HARD = {"MATH102", "MATH201", "CS211", "CS311", "CS342", "CS441", "IT351", "CE221"}
SURVEY_QUESTIONS = ["Course objectives were clear", "The instructor explained well",
                    "Assessment was fair", "Materials were useful", "Overall satisfaction"]
GOOD = ["Excellent instructor", "Very useful course", "الشرح ممتاز", "Great labs"]
BAD = ["Exam was too hard", "Need more examples", "المحتوى كتير على الوقت", "More labs please"]


def course_difficulty(code: str, level: int) -> float:
    if code.startswith("HUM"):
        return -0.6
    return 0.15 * level + (0.8 if code in HARD else 0.0)


def mark(student: dict, code: str, level: int, prereq_points: list, rng) -> int:
    """mark = base + ability + matching aptitude - difficulty + prerequisite effect + noise"""
    aptitude = student["math"] if code.startswith(("MATH", "PHYS", "EE")) else \
        0.0 if code.startswith("HUM") else student["programming"]
    prereq_effect = 5 * (np.mean(prereq_points) - 2.7) if prereq_points else 0
    value = (72 + 9 * student["ability"] + 6 * aptitude - 10 * course_difficulty(code, level)
             + prereq_effect + rng.normal(0, 10))
    return int(np.clip(round(value), 0, 100))


def simulate_student(cat: Catalog, sid: str, student: dict, terms: list, rng) -> tuple:
    records, status_text, probation_terms = [], "ACTIVE", 0
    for year, term in terms:
        status = student_status(records)
        if records and requirements_done(cat, status, student["major"]):
            status_text = "GRADUATED"
            break
        _, max_hours = allowed_hours(status, term)
        if term == "SUMMER":                        # only students behind; 60% of them take it
            if not max_hours or rng.random() > CONFIG["synthetic"]["summer_share"]:
                continue
        else:
            probation_terms = probation_terms + 1 if status["probation"] else 0
            if probation_terms > 3:                 # could not leave probation in 3 terms
                status_text = "DISMISSED"
                break
        options = eligible_courses(cat, status, student["major"], term)
        # failed courses first, then mandatory (lowest level first), then random electives
        options["order"] = options.kind.map({"Retake (F)": 0, "Improve grade": 3, "New": 1}) \
            + ((options.type == "E") & ~options.prereq_of_mandatory) \
            + options.level / 10 + rng.random(len(options)) / 20
        used, electives = 0, elective_hours_done(cat, status, study_plan(status, student["major"]))
        for c in options.sort_values("order").itertuples():
            quota = CONFIG["elective_hours"].get(c.category, 0)
            quota_full = electives.get(c.category, 0) >= quota and not c.prereq_of_mandatory
            if used + c.hours > max_hours or (c.type == "E" and c.kind == "New" and quota_full):
                continue
            used += c.hours
            if c.type == "E":
                electives[c.category] = electives.get(c.category, 0) + c.hours
            prereqs = [status["best"][p] for p in cat.prereqs.get(c.code, ()) if p in status["best"]]
            m = mark(student, c.code, c.level, prereqs, rng)
            records.append({"student_id": sid, "code": c.code, "academic_year": year, "term": term,
                            "mark": m, "letter": letter_of(m), "points": POINTS[letter_of(m)],
                            "hours": c.hours, "term_index": data.term_index(year, term)})
    if status_text == "ACTIVE" and requirements_done(cat, student_status(records), student["major"]):
        status_text = "GRADUATED"                   # finished in the last simulated term
    return records, status_text


def generate():
    cfg = CONFIG["synthetic"]
    rng = np.random.default_rng(cfg["seed"])
    cat = Catalog(data.courses(), data.plan(), data.prerequisites())
    names = list(PROFILES)
    shares = [PROFILES[p][0] for p in names]
    intakes = range(cfg["first_intake"], cfg["last_intake"] + 1)
    students, enrollments = [], []
    for i in range(cfg["students"]):
        intake = intakes[i % len(intakes)]
        _, ability, math, programming = PROFILES[names[rng.choice(len(names), p=shares)]]
        student = {"ability": ability + rng.normal(0, 0.5), "math": math + rng.normal(0, 0.5),
                   "programming": programming + rng.normal(0, 0.5),
                   "major": rng.choice(["CS", "IS", "IT", "MM"], p=[0.3, 0.3, 0.2, 0.2])}
        # terms from the intake First term up to the First term of the last intake year (now)
        terms = [(f"{y}/{y + 1}", t) for y in range(intake, cfg["last_intake"] + 1)
                 for t in ("FIRST", "SECOND", "SUMMER")][:-2]
        sid = f"S{intake}-{i:04d}"
        records, status = simulate_student(cat, sid, student, terms, rng)
        students.append({"student_id": sid, "intake_year": intake, "major": student["major"],
                         "status": status})
        enrollments += records
    enr = pd.DataFrame(enrollments)
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(students).to_csv(DATA_DIR / "students.csv", index=False)
    dirty = add_noise(enr.drop(columns=["hours", "term_index"]), rng)
    dirty.to_csv(DATA_DIR / "enrollments.csv", index=False)
    make_surveys(enr, rng).to_csv(DATA_DIR / "surveys.csv", index=False)
    make_documents(enr, rng).to_csv(DATA_DIR / "documents.csv", index=False)
    print(f"{len(students)} students, {len(enr)} enrollments written to {DATA_DIR}")


def add_noise(enr: pd.DataFrame, rng, share: float = 0.01) -> pd.DataFrame:
    """Make the file look like a real registration export: about 1% of the rows get each
    kind of problem that data.clean_enrollments() must detect and fix."""
    enr = enr.copy()
    enr["mark"] = enr.mark.astype(float)

    def some():                                   # random rows for one kind of problem
        return rng.choice(len(enr), int(share * len(enr)), replace=False)

    rows = some()
    enr.loc[enr.index[rows], "code"] = enr.code.iloc[rows].str.lower() + " "      # 'cs141 '
    rows = some()
    enr.loc[enr.index[rows], "term"] = enr.term.iloc[rows].map(
        {"FIRST": "First term", "SECOND": "Term 2", "SUMMER": "summer"})            # other spellings
    enr.loc[enr.index[some()], "mark"] = np.nan                                     # missing mark
    rows = some()[: len(enr) // 300]
    enr.loc[enr.index[rows], "mark"] = enr.mark.iloc[rows] + 100                    # typing error
    duplicates = enr.iloc[some()]                                                   # entered twice
    enr["mark"] = enr.mark.astype("Int64")
    duplicates = duplicates.assign(mark=duplicates.mark.astype("Int64"))
    return pd.concat([enr, duplicates]).sort_values(["student_id", "academic_year"], kind="stable")


def make_surveys(enr: pd.DataFrame, rng) -> pd.DataFrame:
    """Anonymous course evaluations (1-5). Satisfaction rises with the course's grades."""
    rows = []
    for (code, year, term), g in enr.groupby(["code", "academic_year", "term"]):
        if len(g) < 5:
            continue
        base = 3.5 + 0.5 * (g.points.mean() - 2.6)
        for _ in range(min(15, len(g) // 2)):
            answers = np.clip(np.round(base + rng.normal(0, 0.8, len(SURVEY_QUESTIONS))), 1, 5)
            comment = rng.choice(GOOD if answers.mean() >= 3.5 else BAD) if rng.random() < 0.3 else ""
            rows.append({"code": code, "academic_year": year, "term": term,
                         **{f"q{k + 1}": int(a) for k, a in enumerate(answers)}, "comment": comment})
    return pd.DataFrame(rows)


TEMPLATES = {
    "Course Specification": ["Course specification of {name} ({code}), {hours} credit hours.",
                             "Intended learning outcomes: knowledge, intellectual and practical skills.",
                             "Assessment: coursework 50%, final exam 50%.", "توصيف مقرر {name_ar}"],
    "Course Report": ["Course report of {name} ({code}) for {year}.",
                      "Students: {n}. Pass rate: {pass_rate:.0f}%. Average points: {avg:.2f}.",
                      "Improvement plan: more tutorials and practical examples.", "تقرير مقرر"],
    "Exam Paper": ["Final exam of {name} ({code}), {year}. Time: 2 hours.",
                   "Question 1: define the main concepts. Question 2: solve the problem.",
                   "Model answer and marking scheme attached.", "امتحان نهاية الفصل الدراسي"],
    "Survey Report": ["Student survey results for {name} ({code}), {year}.",
                      "Respondents evaluated objectives, teaching, assessment and materials.",
                      "Results were shared with the course coordinator.", "استبيان تقييم المقرر"],
    "Meeting Minutes": ["Minutes of the quality assurance committee meeting, {year}.",
                        "Agenda: course reports, survey results and accreditation evidence.",
                        "Decision: complete missing course specifications.", "محضر اجتماع لجنة الجودة"],
}


def make_documents(enr: pd.DataFrame, rng, n: int = 100) -> pd.DataFrame:
    courses = data.courses().set_index("code")
    offerings = enr.groupby(["code", "academic_year"])
    keys = list(offerings.groups)
    rows = []
    for i in range(n):
        doc_type = list(TEMPLATES)[i % len(TEMPLATES)]
        code, year = keys[rng.integers(len(keys))]
        g, c = offerings.get_group((code, year)), courses.loc[code]
        own = list(rng.choice(TEMPLATES[doc_type], 2, replace=False))
        other = TEMPLATES[list(TEMPLATES)[rng.integers(len(TEMPLATES))]]
        lines = own + [other[rng.integers(4)]]                 # real documents overlap
        text = "\n".join(lines).format(
            code=code, name=c.name_en, name_ar=c.name_ar, hours=c.hours, year=year,
            n=len(g), pass_rate=100 * (g.points >= 1).mean(), avg=g.points.mean())
        rows.append({"doc_id": f"D{i + 1:03d}", "title": f"{doc_type} - {code} {c.name_en} ({year})",
                     "doc_type": doc_type, "code": code, "academic_year": year, "text": text})
    return pd.DataFrame(rows)


if __name__ == "__main__":
    generate()
