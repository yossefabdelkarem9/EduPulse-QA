"""Synthetic Quality-Assurance documents (plain text) built from the real course catalog
and the synthetic grades/surveys, so the archive has realistic content to search."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from src.constants import SURVEY_QUESTIONS

DOC_TYPES = ["Course Specification", "Course Report", "Exam Paper", "Survey Report",
             "Meeting Minutes"]

SHARED = [
    "This document is part of the quality assurance archive of the Faculty of Computers and Information.",
    "Prepared in line with the NAQAAE accreditation standards.",
    "كلية الحاسبات والمعلومات - جامعة أسيوط - وحدة ضمان الجودة",
    "Program: Bachelor of Computers and Information (credit-hour system).",
]
SPEC_LINES = [
    "Course aims: provide students with the fundamental concepts of {name}.",
    "Intended learning outcomes (ILOs): knowledge and understanding, intellectual skills, professional and practical skills, general and transferable skills.",
    "Teaching and learning methods: lectures, tutorials, laboratory sessions, assignments.",
    "Assessment methods: periodic quizzes and assignments (25%), midterm exam (25%), final exam (50%).",
    "Credit hours: {hours}. Level: {level}. Prerequisites: {prereqs}.",
    "Course contents: introduction to {name}; core principles; applications; case studies.",
    "List of references: course notes, essential textbooks, recommended books and periodicals.",
    "توصيف مقرر: {name_ar}",
    "Facilities required: lecture halls, computer labs, data show.",
]
REPORT_LINES = [
    "Course report for {name} ({code}), academic year {year}, {term} semester.",
    "Number of students registered: {n}. Number of students who completed the course: {n}.",
    "Pass rate: {pass_rate:.0f}%. Average grade points: {mean:.2f}.",
    "Grade distribution: {dist}.",
    "Topics taught versus planned: all planned topics were covered.",
    "Strengths: student engagement in labs. Areas for improvement: {improve}.",
    "Action plan for the next academic year: {action}.",
    "تقرير مقرر - نسبة النجاح {pass_rate:.0f}%",
    "Comments from external evaluator: satisfactory course delivery.",
]
EXAM_LINES = [
    "Final examination - {name} ({code}) - {term} {year}. Time allowed: 2 hours. Total marks: 50.",
    "Answer all questions. Question 1: define the main concepts of {name}.",
    "Question 2: explain with an example how {topic} works. (10 marks)",
    "Question 3: solve the following problem and justify your answer. (15 marks)",
    "Question 4: compare between two approaches discussed in the lectures. (10 marks)",
    "امتحان نهاية الفصل الدراسى - الزمن ساعتان",
    "Model answer and marking scheme are attached for moderation.",
    "Exam committee: course coordinator and second examiner.",
]
SURVEY_LINES = [
    "Student course evaluation survey results for {name} ({code}), {term} {year}.",
    "Number of respondents: {resp}. Overall satisfaction: {sat:.2f} out of 5.",
    "Highest rated item: {best}. Lowest rated item: {worst}.",
    "Students' comments were analyzed and shared with the course coordinator.",
    "استبيان تقييم المقرر من وجهة نظر الطلاب",
    "Recommendation: {action}.",
]
MINUTES_LINES = [
    "Minutes of the {committee} meeting held on {date}.",
    "Attendance: Vice Dean for Education, QA unit director, heads of departments, student representatives.",
    "Agenda item 1: review of course reports for the {term} semester {year}.",
    "Agenda item 2: discussion of student survey results and improvement plans.",
    "Agenda item 3: follow-up of the self-study report for accreditation.",
    "Decision: departments must submit missing course specifications within two weeks.",
    "Decision: approve the academic advising plan for students under academic probation.",
    "محضر اجتماع لجنة ضمان الجودة",
    "The meeting was adjourned; next meeting in one month.",
]
IMPROVE = ["more practical examples", "updating the references", "more lab hours",
           "balancing the exam difficulty", "earlier feedback on assignments"]
ACTIONS = ["add weekly tutorials", "update the course specification", "introduce a mini project",
           "review the assessment rubric", "offer extra office hours for weak students"]
COMMITTEES = ["Quality Assurance Committee", "Education and Students Affairs Committee",
              "Faculty Council", "Department Council"]


def _sample(rng, lines, k):
    idx = sorted(rng.choice(len(lines), size=min(k, len(lines)), replace=False))
    return [lines[i] for i in idx]


def generate_documents(courses: pd.DataFrame, pre: pd.DataFrame, enr: pd.DataFrame,
                       surveys: pd.DataFrame, out_dir: Path, rng, n_docs: int) -> pd.DataFrame:
    out_dir.mkdir(parents=True, exist_ok=True)
    course_idx = courses.set_index("course_code")
    graded = enr[enr.points.notna()]
    offerings = graded.groupby(["course_code", "academic_year", "term"]).filter(lambda g: len(g) >= 8)
    offering_keys = offerings[["course_code", "academic_year", "term"]].drop_duplicates().values.tolist()
    survey_groups = {k: g for k, g in surveys.groupby(["course_code", "academic_year", "term"])}

    rows = []
    for i in range(n_docs):
        doc_type = DOC_TYPES[i % len(DOC_TYPES)]
        code, year, term = offering_keys[rng.integers(len(offering_keys))]
        c = course_idx.loc[code]
        ctx = {"code": code, "name": c.name_en, "name_ar": c.name_ar, "year": year,
               "term": term.title(), "hours": c.credit_hours, "level": c.level,
               "topic": c.name_en.split()[-1].lower(),
               "prereqs": ", ".join(sorted(set(pre[pre.course_code == code].prereq_code))) or "none",
               "improve": IMPROVE[rng.integers(len(IMPROVE))],
               "action": ACTIONS[rng.integers(len(ACTIONS))]}
        g = offerings[(offerings.course_code == code) & (offerings.academic_year == year)
                      & (offerings.term == term)]
        ctx.update(n=len(g), pass_rate=100 * (g.points >= 1.0).mean(), mean=g.points.mean(),
                   dist=", ".join(f"{k}: {v}" for k, v in g.letter.value_counts().sort_index().items()))
        s = survey_groups.get((code, year, term))
        if s is not None and len(s):
            means = s[[f"q{k + 1}" for k in range(len(SURVEY_QUESTIONS))]].mean()
            ctx.update(resp=len(s), sat=means.mean(), best=SURVEY_QUESTIONS[int(means.values.argmax())],
                       worst=SURVEY_QUESTIONS[int(means.values.argmin())])
        else:
            ctx.update(resp=0, sat=0.0, best="-", worst="-")
        ctx.update(committee=COMMITTEES[rng.integers(len(COMMITTEES))],
                   date=f"{year[:4] if term == 'FALL' else year[5:]}-{rng.integers(1, 13):02d}-{rng.integers(1, 28):02d}")

        if doc_type == "Course Specification":
            lines, title, course = _sample(rng, SPEC_LINES, 5), f"Course Specification - {code} {c.name_en}", code
        elif doc_type == "Course Report":
            lines, title, course = _sample(rng, REPORT_LINES, 5), f"Course Report - {code} {c.name_en} ({year} {term.title()})", code
        elif doc_type == "Exam Paper":
            lines, title, course = _sample(rng, EXAM_LINES, 4), f"Final Exam - {code} {c.name_en} ({year} {term.title()})", code
        elif doc_type == "Survey Report":
            lines, title, course = _sample(rng, SURVEY_LINES, 4), f"Survey Report - {code} {c.name_en} ({year} {term.title()})", code
        else:
            lines, title, course = _sample(rng, MINUTES_LINES, 4), f"Minutes - {ctx['committee']} ({ctx['date']})", ""
        # real documents overlap: a report mentions exams, minutes mention surveys, ...
        pools = {"Course Specification": SPEC_LINES, "Course Report": REPORT_LINES,
                 "Exam Paper": EXAM_LINES, "Survey Report": SURVEY_LINES,
                 "Meeting Minutes": MINUTES_LINES}
        others = [t for t in pools if t != doc_type]
        for _ in range(rng.integers(1, 4)):
            other = pools[others[rng.integers(len(others))]]
            lines.append(other[rng.integers(1, len(other))])
        lines = _sample(rng, lines, max(4, len(lines) - 2))   # some documents are short
        lines = [l.format(**ctx) for l in lines] + _sample(rng, SHARED, 2)
        rng.shuffle(lines[1:])
        text = "\n".join(lines)
        doc_id = f"D{i + 1:04d}"
        file_name = f"{doc_id}.txt"
        (out_dir / file_name).write_text(f"{title}\n\n{text}", encoding="utf-8")
        rows.append({"doc_id": doc_id, "title": title, "doc_type": doc_type,
                     "department": c.dept if course else "QA Unit", "course_code": course,
                     "academic_year": year, "file_name": file_name, "text": text,
                     "uploaded_at": f"{year[:4]}-10-01", "source": "synthetic"})
    return pd.DataFrame(rows)
