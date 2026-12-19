"""The data-mining techniques of the project.

Archive (text mining)      TF-IDF + cosine similarity search, Naive Bayes document classifier
Student performance        K-Means clustering
Course outcomes            Apriori association rules (written from scratch)
Course-taking sequences    sequential patterns "A -> B" (written from scratch)
"""
import re
from itertools import combinations

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.decomposition import PCA
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics import classification_report, confusion_matrix, davies_bouldin_score, \
    silhouette_score
from sklearn.model_selection import cross_val_predict
from sklearn.naive_bayes import MultinomialNB
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler


# ───────────────────────────── 1. Archive: text mining ─────────────────────────────
def clean_text(text: str) -> str:
    """Lowercase, unify Arabic letter forms, remove punctuation."""
    text = str(text).lower()
    text = re.sub("[إأآ]", "ا", text).replace("ة", "ه").replace("ى", "ي")
    return re.sub(r"[^\w\s]", " ", text)


def search(docs: pd.DataFrame, query: str, top: int = 10) -> pd.DataFrame:
    """Rank documents by cosine similarity between their TF-IDF vector and the query's."""
    vectorizer = TfidfVectorizer(preprocessor=clean_text, stop_words="english")
    matrix = vectorizer.fit_transform(docs.title + " " + docs.text)
    query_vec = vectorizer.transform([query])
    scores = (matrix @ query_vec.T).toarray().ravel()     # vectors are normalized -> cosine
    result = docs.assign(score=scores)
    return result[result.score > 0].sort_values("score", ascending=False).head(top)


def document_classifier(docs: pd.DataFrame):
    """Naive Bayes on TF-IDF: suggests the type of an uploaded document.
    Returns the trained model and its 5-fold cross-validated evaluation:
    precision / recall / F1 per type and the confusion matrix."""
    model = make_pipeline(TfidfVectorizer(preprocessor=clean_text), MultinomialNB())
    predicted = cross_val_predict(model, docs.text, docs.doc_type, cv=5)
    labels = sorted(docs.doc_type.unique())
    report = pd.DataFrame(classification_report(docs.doc_type, predicted, output_dict=True)).T
    confusion = pd.DataFrame(confusion_matrix(docs.doc_type, predicted, labels=labels),
                             index=labels, columns=labels)
    return model.fit(docs.text, docs.doc_type), {"report": report.round(2), "confusion": confusion,
                                                 "accuracy": report.loc["accuracy", "f1-score"]}


# ───────────────────────────── 2. Clustering students ─────────────────────────────
MATH_COURSES = ("MATH", "PHYS", "EE")              # course code prefixes
PROGRAMMING_COURSES = ("CS", "IS", "IT", "MM", "CE")


def student_features(enr: pd.DataFrame) -> pd.DataFrame:
    """One row per student: CGPA, average in math courses, average in programming courses,
    number of failed courses."""
    best = enr.groupby(["student_id", "code"], as_index=False).agg(points=("points", "max"),
                                                                     hours=("hours", "first"))
    best["weighted"] = best.points * best.hours
    g = best.groupby("student_id")
    return pd.DataFrame({
        "cgpa": g.weighted.sum() / g.hours.sum(),
        "math_avg": best[best.code.str.startswith(MATH_COURSES)].groupby("student_id").points.mean(),
        "programming_avg": best[best.code.str.startswith(PROGRAMMING_COURSES)].groupby("student_id").points.mean(),
        "failed_courses": enr[enr.letter == "F"].groupby("student_id").size(),
    }).fillna({"failed_courses": 0}).dropna()


def cluster_students(features: pd.DataFrame, k: int) -> dict:
    """K-Means on standardized features; PCA to 2-D only for the chart."""
    X = StandardScaler().fit_transform(features)
    labels = KMeans(n_clusters=k, n_init=10, random_state=42).fit_predict(X)
    xy = PCA(n_components=2).fit_transform(X)
    profile = features.groupby(labels).mean().round(2)
    profile["students"] = np.bincount(labels)
    return {"labels": labels, "x": xy[:, 0], "y": xy[:, 1], "profile": profile,
            "silhouette": silhouette_score(X, labels),
            "davies_bouldin": davies_bouldin_score(X, labels)}


# ───────────────────────────── 3. Apriori ─────────────────────────────
def grade_band(points: float) -> str:
    return "High" if points >= 3.3 else "Low" if points < 2.0 else "Mid"


def outcome_transactions(enr: pd.DataFrame, min_share: float = 0.3) -> list[set]:
    """One transaction per student; items like 'MATH102=Low'. Only courses taken by at least
    `min_share` of the students are used."""
    best = enr.groupby(["student_id", "code"]).points.max().reset_index()
    common = best.code.value_counts()
    common = common[common >= min_share * best.student_id.nunique()].index
    best = best[best.code.isin(common)]
    items = best.code + "=" + best.points.map(grade_band)
    return items.groupby(best.student_id).apply(set).tolist()


def apriori(transactions: list[set], min_support: float, max_size: int = 3) -> dict:
    """Frequent itemsets {itemset: support}, level by level:
    count single items -> join frequent k-itemsets into (k+1)-candidates -> keep the
    candidates whose every subset is frequent -> count their support."""
    n = len(transactions)
    counts = {}
    for t in transactions:
        for item in t:
            counts[frozenset([item])] = counts.get(frozenset([item]), 0) + 1
    level = {s: c / n for s, c in counts.items() if c / n >= min_support}
    frequent = dict(level)
    for size in range(2, max_size + 1):
        candidates = {a | b for a, b in combinations(level, 2) if len(a | b) == size}
        candidates = {c for c in candidates
                      if all(frozenset(s) in level for s in combinations(c, size - 1))}
        level = {}
        for c in candidates:
            support = sum(c <= t for t in transactions) / n
            if support >= min_support:
                level[c] = support
        frequent.update(level)
    return frequent


def association_rules(frequent: dict, min_confidence: float) -> pd.DataFrame:
    """Rules A => B with support, confidence = P(B|A) and lift = confidence / P(B)."""
    rows = []
    for itemset, support in frequent.items():
        for size in range(1, len(itemset)):
            for a in map(frozenset, combinations(itemset, size)):
                b = itemset - a
                confidence = support / frequent[a]
                if confidence >= min_confidence:
                    rows.append({"if": ", ".join(sorted(a)), "then": ", ".join(sorted(b)),
                                 "support": round(support, 3), "confidence": round(confidence, 2),
                                 "lift": round(confidence / frequent[b], 2)})
    return pd.DataFrame(rows, columns=["if", "then", "support", "confidence", "lift"]) \
        .sort_values("lift", ascending=False)


# ───────────────────────────── 4. Course-taking sequences ─────────────────────────────
def sequential_patterns(enr: pd.DataFrame, students: list, min_support: float) -> pd.Series:
    """Support of every ordered pair 'A -> B' (A taken in an earlier term than B) among the
    given students. A retake is its own item, e.g. 'MATH102 (retake)'."""
    sub = enr[enr.student_id.isin(students)].sort_values("term_index")
    is_retake = sub.duplicated(["student_id", "code"])
    sub = sub.assign(item=np.where(is_retake, sub.code + " (retake)", sub.code))
    counts = {}
    for _, s in sub.groupby("student_id"):
        terms = s.groupby("term_index").item.apply(set).tolist()
        pairs = {(a, b) for i, earlier in enumerate(terms) for later in terms[i + 1:]
                 for a in earlier for b in later}
        for p in pairs:
            counts[p] = counts.get(p, 0) + 1
    support = pd.Series({f"{a} → {b}": c / len(students) for (a, b), c in counts.items()})
    return support[support >= min_support]


def compare_sequences(enr: pd.DataFrame, cgpa: pd.Series, courses: list, min_support: float = 0.2):
    """Patterns of the top 25% vs the bottom 25% students (by CGPA) over chosen courses."""
    enr = enr[enr.code.isin(courses)]
    top = cgpa[cgpa >= cgpa.quantile(0.75)].index.tolist()
    bottom = cgpa[cgpa <= cgpa.quantile(0.25)].index.tolist()
    table = pd.DataFrame({"top 25%": sequential_patterns(enr, top, min_support),
                          "bottom 25%": sequential_patterns(enr, bottom, min_support)}).fillna(0)
    table["difference"] = table["top 25%"] - table["bottom 25%"]
    return table.sort_values("difference")


# ───────────────────────────── 5. Descriptive statistics ─────────────────────────────
def course_statistics(enr: pd.DataFrame, courses: pd.DataFrame) -> pd.DataFrame:
    """Average grade and fail rate of each course (first attempt)."""
    first = enr.sort_values("term_index").drop_duplicates(["student_id", "code"])
    stats = first.groupby("code").agg(students=("student_id", "count"),
                                      avg_points=("points", "mean"),
                                      fail_rate=("letter", lambda s: (s == "F").mean()))
    return stats.join(courses.set_index("code")[["name_en"]]).round(2) \
        .sort_values("avg_points").reset_index()
