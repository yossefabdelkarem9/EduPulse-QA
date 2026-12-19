"""Academic advisor: recommends next term's courses.

1. Eligible courses come from the bylaw rules (src/rules.py).
2. Each course gets a target grade (default B, the student can change it: "what if I get A?").
3. Effect on the CGPA:  a new course adds points AND hours;
                        a retake replaces the old grade -> adds points but NO new hours.
4. Recommendation order (filled until the allowed credit hours are reached):
   1) failed courses — the bylaw says they must be retaken (mandatory ones first)
   2) mandatory courses, and electives that are a prerequisite of a mandatory course:
      the course that unlocks the most remaining courses first, then the lowest level
   3) improvement retakes (only allowed while CGPA < 2.0) — biggest CGPA gain first
   4) other electives: the category with the most hours still missing first
      (specialization before humanities), then the course that unlocks more,
      then the one students usually score highest in.
   Electives stop when the category's missing hours are filled. If the plan is below the
   minimum load (12 h), one course is swapped for a bigger one when that fixes it.
5. graduation_path: repeats the recommendation term after term (assuming the target grade,
   summer terms of up to 9 hours for students who are behind) to show how many terms are left and the expected
   graduation term; a summer only while the student is behind. Students in years 1-2 follow the
   general plan (the major starts in year 3) and never take a course of a later year; from year 3
   an elective may be one year early.
"""
from itertools import combinations

import pandas as pd

from src import data
from src.data import CONFIG
from src.rules import (GENERAL, POINTS, Catalog, allowed_hours, eligible_courses, remaining_requirements,
                       study_plan,
                       requirements_done, student_status, unlocks)


def expected_cgpa(status: dict, courses: pd.DataFrame) -> float:
    """CGPA after taking `courses` (columns: kind, hours, target_points, old_points)."""
    points, hours = status["points"], status["gpa_hours"]
    for c in courses.itertuples():
        if c.kind == "New":
            points += c.target_points * c.hours
            hours += c.hours
        else:                                     # retake: the better grade replaces the old one
            points += max(c.target_points - c.old_points, 0) * c.hours
    return points / hours if hours else 0.0


def recommend(status: dict, eligible: pd.DataFrame, course_avg: dict, max_hours: int,
              target: str = CONFIG["default_target_grade"], unlock: dict | None = None,
              electives_left: dict | None = None, min_hours: int = 0,
              allow_extra: bool = True) -> pd.DataFrame:
    """Return the eligible courses with target grade, CGPA effect, 'unlocks' and a 'recommended' flag.
    unlock: course -> number of remaining courses it opens (rules.unlocks).
    electives_left: category -> elective hours still missing (rules.remaining_requirements)."""
    unlock, electives_left = unlock or {}, dict(electives_left or {})
    df = eligible.copy()
    df["target"] = target
    df["target_points"] = POINTS[target]
    df["usual_points"] = df.code.map(course_avg)                     # mined from the records
    df["unlocks"] = df.code.map(unlock).fillna(0).astype(int)
    df["cgpa_effect"] = [expected_cgpa(status, df.iloc[[i]]) - status["cgpa"] for i in range(len(df))]

    def priority(c):
        usual = c.usual_points if c.usual_points == c.usual_points else 0
        if c.kind == "Retake (F)":
            return (1, c.type != "R", -c.unlocks, c.level)
        if c.kind == "New" and (c.type == "R" or c.prereq_of_mandatory):
            return (2, -c.unlocks, c.level, 0)
        if c.kind == "Improve grade":
            return (3, -c.cgpa_effect, 0, 0)
        return (4, -electives_left.get(c.category, 0), -c.unlocks, -usual)

    df["order"] = [priority(c) for c in df.itertuples()]
    df = df.sort_values(["order", "code"]).reset_index(drop=True)
    used, flags = 0, []
    for c in df.itertuples():
        is_new_elective = c.kind == "New" and c.type == "E" and not c.prereq_of_mandatory
        take = used + c.hours <= max_hours and not (
            is_new_elective and electives_left and electives_left.get(c.category, 0) <= 0)
        if take and c.type == "E" and c.kind != "Improve grade" and c.category in electives_left:
            electives_left[c.category] -= c.hours          # a failed elective retaken also counts
        flags.append(take)
        used += c.hours if take else 0
    if used < min_hours:                          # below the minimum load: swap one course
        flags = reach_minimum(df, flags, used, min_hours, max_hours, electives_left, allow_extra)
    df["recommended"] = pd.Series(flags, index=df.index, dtype=bool)
    return df.drop(columns="order")


def reach_minimum(df: pd.DataFrame, flags: list, used: int, min_hours: int, max_hours: int,
                  electives_left: dict, allow_extra: bool = True) -> list:
    """Below the minimum load: drop at most one less important course (improvement or plain
    elective — never a failed or mandatory one) and add one or two courses left out, so the
    load lands between min_hours and max_hours. Most important options are tried first;
    an elective beyond the hours the student still needs is used only if nothing else works
    (the minimum load is a bylaw rule, a few extra elective hours are not a problem)."""
    important = [c.kind == "Retake (F)" or (c.kind == "New" and (c.type == "R" or c.prereq_of_mandatory))
                 for c in df.itertuples()]
    for extra in (False, True) if allow_extra else (False,):   # last resort: extra elective
        open_ = [j for j, f in enumerate(flags) if not f and (
            extra or important[j] or df.kind[j] != "New" or electives_left.get(df.category[j], 0) > 0)]
        for i in [None] + [i for i in reversed(range(len(flags))) if flags[i] and not important[i]]:
            base = used - (df.hours[i] if i is not None else 0)
            for size in (1, 2):
                options = list(combinations(open_, size))
                if extra:                         # as few extra hours as possible
                    options.sort(key=lambda add: sum(df.hours[j] for j in add))
                for add in options:
                    if min_hours <= base + sum(df.hours[j] for j in add) <= max_hours:
                        new = list(flags)
                        if i is not None:
                            new[i] = False
                        for j in add:
                            new[j] = True
                        return new
    return flags


def plan_for(cat: Catalog, status: dict, major: str, term: str, course_avg: dict,
             target: str = CONFIG["default_target_grade"]) -> pd.DataFrame:
    """Eligible courses of `term` with the recommendation (everything the advisor page shows).
    In years 1-2 the student follows the general plan (no major yet)."""
    eligible = eligible_courses(cat, status, major, term)
    plan = study_plan(status, major, term)
    low, high = allowed_hours(status, term)
    left = remaining_requirements(cat, status, plan)
    # a student who needs fewer than 12 hours to graduate is not held to the minimum load
    graduating = plan != GENERAL and left["hours"] < CONFIG["min_hours"]
    return recommend(status, eligible, course_avg, high, target, unlocks(cat, status, plan),
                     left["electives"], min(low, left["hours"]), allow_extra=not graduating)


def graduation_path(cat: Catalog, records: list[dict], major: str, year: str, term: str, course_avg: dict,
                    target: str = CONFIG["default_target_grade"], summer: bool = True,
                    max_terms: int = 16) -> list[dict] | None:
    """Follows the recommendation term after term, as if the student gets `target` in every
    course. A summer is used only while the student is behind (rules.summer_allowed). A student still in the general years (years 1-2)
    is followed until the general years are done (the major is chosen then).
    Returns [{term, courses, hours, cgpa}], or None if stuck."""
    records, path = list(records), []
    general = study_plan(student_status(records), major) == GENERAL
    for _ in range(max_terms):
        status = student_status(records)
        if (study_plan(status, major) != GENERAL) if general else requirements_done(cat, status, major):
            return path
        chosen = plan_for(cat, status, major, term, course_avg, target)
        chosen = chosen[chosen.recommended]
        if len(chosen) or term != "SUMMER":                   # an empty summer is just skipped
            records += [{"code": c.code, "points": POINTS[target], "hours": c.hours,
                         "term_index": data.term_index(year, term)} for c in chosen.itertuples()]
            path.append({"term": data.term_label(year, term), "courses": list(chosen.code),
                         "hours": int(chosen.hours.sum()), "cgpa": student_status(records)["cgpa"]})
        year, term = data.following_term(year, term, summer)
    return None


def grade_needed(status: dict, courses: pd.DataFrame, goal: float) -> str | None:
    """Lowest grade that, earned in every selected course, reaches the goal CGPA."""
    for letter in sorted(POINTS, key=POINTS.get):                    # F upwards
        if expected_cgpa(status, courses.assign(target_points=POINTS[letter])) >= goal:
            return letter
    return None
