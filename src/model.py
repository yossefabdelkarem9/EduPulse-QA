"""Machine learning: early warning for students.

Problem. After a student finishes a term, predict the NEXT term:
  1. risk      (classification) — will the CGPA after next term be below 2.0 (probation)?
               The predicted probability gives the severity: Low / Medium / High.
  2. next GPA  (regression)     — the GPA the student will get in the next term.

Data. One row = one student after one term (a "snapshot"). Features use only what is
known at that moment (no data leakage); the targets come from the following term.

Models. Single models (Logistic/Linear Regression, Decision Tree, KNN) are compared
with ensembles (Random Forest = bagging, Gradient Boosting = boosting).
Train/test split is by STUDENT, so no student appears in both sets."""
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import (GradientBoostingClassifier, GradientBoostingRegressor,
                              RandomForestClassifier, RandomForestRegressor)
from sklearn.linear_model import LinearRegression, LogisticRegression
from sklearn.metrics import (accuracy_score, confusion_matrix, f1_score, mean_absolute_error,
                             mean_squared_error, precision_score, r2_score, recall_score,
                             roc_auc_score, roc_curve)
from sklearn.model_selection import GridSearchCV, GroupKFold, GroupShuffleSplit
from sklearn.neighbors import KNeighborsClassifier
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.tree import DecisionTreeClassifier, DecisionTreeRegressor

from src.data import CONFIG, ROOT
from src.mining import MATH_COURSES, PROGRAMMING_COURSES

NUMERIC = ["cgpa", "term_gpa", "passed_hours", "failed_now", "math_avg", "programming_avg",
           "terms_done", "on_probation", "next_hours"]
CATEGORICAL = ["major"]
FEATURES = NUMERIC + CATEGORICAL
MODELS_DIR = ROOT / "models"


# ───────────────────────────── features ─────────────────────────────
def snapshot(records: list[dict], major: str, next_hours: float) -> dict:
    """Features of a student from the records known so far (feature engineering)."""
    best, hours = {}, {}
    for r in records:
        best[r["code"]] = max(best.get(r["code"], -1.0), r["points"])
        hours[r["code"]] = r["hours"]
    total_hours = sum(hours.values())
    cgpa = sum(best[c] * hours[c] for c in best) / total_hours
    last = max(r["term_index"] for r in records)
    last_term = [r for r in records if r["term_index"] == last]
    math = [p for c, p in best.items() if c.startswith(MATH_COURSES)]
    prog = [p for c, p in best.items() if c.startswith(PROGRAMMING_COURSES)]
    terms = len({r["term_index"] for r in records})
    return {
        "cgpa": cgpa,
        "term_gpa": sum(r["points"] * r["hours"] for r in last_term) / sum(r["hours"] for r in last_term),
        "passed_hours": sum(hours[c] for c in best if best[c] >= 1.0),
        "failed_now": sum(1 for p in best.values() if p < 1.0),
        "math_avg": np.mean(math) if math else cgpa,        # no math course yet -> use the CGPA
        "programming_avg": np.mean(prog) if prog else cgpa,
        "terms_done": terms,
        "on_probation": int(terms >= 2 and cgpa < CONFIG["probation_cgpa"]),
        "next_hours": next_hours,
        "major": major,
    }


def build_dataset(enr: pd.DataFrame, students: pd.DataFrame) -> pd.DataFrame:
    """One row per (student, term that has a next term): features + both targets."""
    major = students.set_index("student_id").major
    rows = []
    for sid, g in enr.groupby("student_id"):
        terms = sorted(g.term_index.unique())
        records = g.to_dict("records")
        for now, nxt in zip(terms, terms[1:]):
            known = [r for r in records if r["term_index"] <= now]
            following = [r for r in records if r["term_index"] == nxt]
            row = snapshot(known, major[sid], sum(r["hours"] for r in following))
            after = snapshot(known + following, major[sid], 0)
            row["next_gpa"] = after["term_gpa"]
            row["at_risk"] = int(after["cgpa"] < CONFIG["probation_cgpa"])
            row["student_id"] = sid
            rows.append(row)
    return pd.DataFrame(rows)


# ───────────────────────────── training ─────────────────────────────
def preprocessing() -> ColumnTransformer:
    """StandardScaler for numbers (needed by Logistic Regression and KNN),
    One-Hot encoding for the major."""
    return ColumnTransformer([("num", StandardScaler(), NUMERIC),
                              ("cat", OneHotEncoder(handle_unknown="ignore"), CATEGORICAL)])


CLASSIFIERS = {
    "Logistic Regression": LogisticRegression(max_iter=1000, class_weight="balanced"),
    "Decision Tree": DecisionTreeClassifier(max_depth=5, class_weight="balanced", random_state=42),
    "KNN": KNeighborsClassifier(n_neighbors=15),
    "Random Forest (ensemble)": RandomForestClassifier(class_weight="balanced", random_state=42),
    "Gradient Boosting (ensemble)": GradientBoostingClassifier(random_state=42),
}
REGRESSORS = {
    "Linear Regression": LinearRegression(),
    "Decision Tree": DecisionTreeRegressor(max_depth=5, random_state=42),
    "Random Forest (ensemble)": RandomForestRegressor(n_estimators=200, min_samples_leaf=5,
                                                      random_state=42, n_jobs=-1),
    "Gradient Boosting (ensemble)": GradientBoostingRegressor(random_state=42),
}


def split(data: pd.DataFrame):
    """80% / 20% split by student (GroupShuffleSplit) to avoid data leakage."""
    train, test = next(GroupShuffleSplit(test_size=0.2, random_state=42)
                       .split(data, groups=data.student_id))
    return data.iloc[train], data.iloc[test]


def train_risk_models(data: pd.DataFrame) -> dict:
    """Trains every classifier, tunes the Random Forest, evaluates on the test set."""
    train, test = split(data)
    X, y, Xt, yt = train[FEATURES], train.at_risk, test[FEATURES], test.at_risk
    results, fitted, curves = [], {}, {}
    for name, estimator in CLASSIFIERS.items():
        model = make_pipeline(preprocessing(), estimator)
        if name.startswith("Random Forest"):               # hyperparameter tuning
            search = GridSearchCV(model, {"randomforestclassifier__n_estimators": [100, 200],
                                          "randomforestclassifier__max_depth": [6, 10],
                                          "randomforestclassifier__min_samples_leaf": [5]},
                                  scoring="f1", cv=GroupKFold(3), n_jobs=-1)
            model = search.fit(X, y, groups=train.student_id).best_estimator_
        else:
            model.fit(X, y)
        proba = model.predict_proba(Xt)[:, 1]
        pred = (proba >= 0.5).astype(int)
        results.append({"model": name, "accuracy": accuracy_score(yt, pred),
                        "precision": precision_score(yt, pred), "recall": recall_score(yt, pred),
                        "f1": f1_score(yt, pred), "roc_auc": roc_auc_score(yt, proba)})
        fpr, tpr, _ = roc_curve(yt, proba)
        curves[name] = (fpr, tpr)
        fitted[name] = model
    table = pd.DataFrame(results).set_index("model").round(3)
    best = table.f1.idxmax()                                # imbalanced classes -> choose by F1
    pred = (fitted[best].predict_proba(Xt)[:, 1] >= 0.5).astype(int)
    return {"table": table, "best": best, "model": fitted[best], "roc": curves,
            "confusion": confusion_matrix(yt, pred), "importance": importance(fitted[best], Xt, yt),
            "train_rows": len(train), "test_rows": len(test), "risk_share": data.at_risk.mean()}


def train_gpa_models(data: pd.DataFrame) -> dict:
    train, test = split(data)
    X, y, Xt, yt = train[FEATURES], train.next_gpa, test[FEATURES], test.next_gpa
    results, fitted = [], {}
    for name, estimator in REGRESSORS.items():
        model = make_pipeline(preprocessing(), estimator).fit(X, y)
        pred = model.predict(Xt)
        mse = mean_squared_error(yt, pred)
        results.append({"model": name, "MAE": mean_absolute_error(yt, pred), "MSE": mse,
                        "RMSE": np.sqrt(mse), "R2": r2_score(yt, pred)})
        fitted[name] = model
    table = pd.DataFrame(results).set_index("model").round(3)
    best = table.RMSE.idxmin()
    return {"table": table, "best": best, "model": fitted[best],
            "actual": yt.values, "predicted": fitted[best].predict(Xt)}


def importance(model, X: pd.DataFrame, y: pd.Series) -> pd.Series:
    """Feature importance by permutation: how much the F1 drops when a feature is shuffled."""
    from sklearn.inspection import permutation_importance
    result = permutation_importance(model, X, y, scoring="f1", n_repeats=5, random_state=42)
    return pd.Series(result.importances_mean, index=X.columns).sort_values()


# ───────────────────────────── using the models ─────────────────────────────
def severity(probability: float) -> str:
    return "High" if probability >= 0.6 else "Medium" if probability >= 0.3 else "Low"


def predict_student(risk_model, gpa_model, records: list[dict], major: str, next_hours: float) -> dict:
    row = pd.DataFrame([snapshot(records, major, next_hours)])[FEATURES]
    probability = float(risk_model.predict_proba(row)[0, 1])
    return {"risk_probability": probability, "severity": severity(probability),
            "next_gpa": float(np.clip(gpa_model.predict(row)[0], 0, 4))}


def save(risk: dict, gpa: dict) -> Path:
    """Saves the two chosen models (models/*.joblib) for later use."""
    MODELS_DIR.mkdir(exist_ok=True)
    joblib.dump(risk["model"], MODELS_DIR / "risk_model.joblib")
    joblib.dump(gpa["model"], MODELS_DIR / "gpa_model.joblib")
    return MODELS_DIR
