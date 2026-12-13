"""Academic advisor: recommends next term's courses that raise the CGPA the most.

1. Eligible courses come from the bylaw rules (src/rules.py).
2. Each course gets a target grade (default B, the student can change it: "what if I get A?").
3. Effect on the CGPA:  a new course adds points AND hours;
                        a retake replaces the old grade -> adds points but NO new hours.
4. Recommendation order (filled until the chosen credit hours are reached):
   failed courses (must be retaken) -> improvement retakes (biggest CGPA gain first)
   -> mandatory courses (lowest level first) -> electives (the ones students usually
   score highest in first — learned from the historical grades).
"""
import pandas as pd

from src.data import CONFIG
from src.rules import POINTS

ORDER = {"Retake (F)": 0, "Improve grade": 1, "New": 2}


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
              target: str = CONFIG["default_target_grade"]) -> pd.DataFrame:
    """Return the eligible courses with target grade, CGPA effect and a 'recommended' flag."""
    df = eligible.copy()
    df["target"] = target
    df["target_points"] = POINTS[target]
    df["usual_points"] = df.code.map(course_avg)                     # mined from the records
    df["cgpa_effect"] = [expected_cgpa(status, df.iloc[[i]]) - status["cgpa"] for i in range(len(df))]

    def priority(c):
        if c.kind != "New":                      # retakes: biggest CGPA gain first
            return (ORDER[c.kind], -c.cgpa_effect)
        if c.type == "R":                        # mandatory: lowest level first
            return (2, c.level)
        return (3, -(c.usual_points if c.usual_points == c.usual_points else 0))   # electives

    df["order"] = [priority(c) for c in df.itertuples()]
    df = df.sort_values("order").reset_index(drop=True)
    used, flags = 0, []
    for c in df.itertuples():
        take = used + c.hours <= max_hours
        flags.append(take)
        used += c.hours if take else 0
    df["recommended"] = flags
    return df.drop(columns="order")


def grade_needed(status: dict, courses: pd.DataFrame, goal: float) -> str | None:
    """Lowest grade that, earned in every selected course, reaches the goal CGPA."""
    for letter in sorted(POINTS, key=POINTS.get):                    # F upwards
        if expected_cgpa(status, courses.assign(target_points=POINTS[letter])) >= goal:
            return letter
    return None
