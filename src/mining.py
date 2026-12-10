"""Module 2 — Student performance & course-sequence pattern mining.

* Clustering:            K-Means (k chosen by elbow + silhouette), PCA for visualization
* Association rules:     Apriori, implemented from scratch (support / confidence / lift)
* Sequential patterns:   PrefixSpan, implemented from scratch (ordered course patterns)
* Descriptive analytics: course difficulty and prerequisite impact
"""
from __future__ import annotations

from itertools import combinations

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.decomposition import PCA
from sklearn.metrics import adjusted_rand_score, silhouette_score
from sklearn.preprocessing import StandardScaler

PROG_DEPTS = {"CS", "IS", "IT", "MM", "CE"}
MATH_DEPTS = {"MATH", "PHYS", "EE"}
# computing courses whose content is mainly mathematical (domain knowledge)
QUANT_COMPUTING = {"CS201", "CS301", "CS302", "CS311", "CS342", "CS431", "CS472", "EE201"}
BANDS = [(3.3, "High"), (2.0, "Mid"), (0.0, "Low")]   # grade-point bands used as items


def best_attempts(enr: pd.DataFrame) -> pd.DataFrame:
    """One row per (student, course) with the best graded result."""
    g = enr[enr.points.notna()]
    return g.loc[g.groupby(["student_id", "course_code"]).points.idxmax()]


# ───────────────────────────────── descriptive analytics ─────────────────────────────────
def course_difficulty(enr: pd.DataFrame, courses: pd.DataFrame, min_students: int = 30) -> pd.DataFrame:
    first = enr[enr.attempt == 1]
    stats = first.groupby("course_code").agg(
        students=("student_id", "nunique"),
        avg_points=("points", "mean"),
        fail_rate=("letter", lambda s: (s == "F").mean()),
        withdraw_rate=("letter", lambda s: (s == "W").mean()))
    stats = stats[stats.students >= min_students].reset_index()
    stats = stats.merge(courses[["course_code", "name_en", "dept", "level"]], on="course_code")
    return stats.sort_values("avg_points")


def prerequisite_impact(enr: pd.DataFrame, prereqs: pd.DataFrame, min_pairs: int = 40) -> pd.DataFrame:
    """How the grade in a prerequisite relates to the first-attempt grade in the next course."""
    best = best_attempts(enr).set_index(["student_id", "course_code"]).points
    first = enr[(enr.attempt == 1) & enr.points.notna()][["student_id", "course_code", "points"]]
    pairs = prereqs[["course_code", "prereq_code"]].drop_duplicates()
    rows = []
    for course, pre in pairs.itertuples(index=False):
        tgt = first[first.course_code == course]
        if tgt.empty:
            continue
        pre_pts = best.reindex(list(zip(tgt.student_id, [pre] * len(tgt)))).to_numpy()
        ok = ~np.isnan(pre_pts)
        if ok.sum() < min_pairs:
            continue
        x, y = pre_pts[ok], tgt.points.to_numpy()[ok]
        weak, strong = y[x < 2.0], y[x >= 3.0]
        rows.append({"prerequisite": pre, "course": course, "students": int(ok.sum()),
                     "correlation": float(np.corrcoef(x, y)[0, 1]),
                     "fail_rate_weak_prereq": float((weak < 1.0).mean()) if len(weak) else np.nan,
                     "fail_rate_strong_prereq": float((strong < 1.0).mean()) if len(strong) else np.nan})
    return pd.DataFrame(rows).sort_values("correlation", ascending=False)


# ─────────────────────────────────────── clustering ───────────────────────────────────────
FEATURES = ["cgpa", "math_strength", "prog_strength", "failed_courses", "avg_load"]
PROFILE_COLS = ["cgpa", "math_avg", "prog_avg", "hum_avg", "failed_courses", "avg_load"]


def student_features(enr: pd.DataFrame, min_terms: int = 2) -> pd.DataFrame:
    best = best_attempts(enr)
    reg = enr[enr.term != "SUMMER"]
    terms = reg.groupby("student_id")[["academic_year", "term"]].apply(
        lambda d: len(d.drop_duplicates()))
    keep = terms[terms >= min_terms].index

    quant = best.dept.isin(MATH_DEPTS) | best.course_code.isin(QUANT_COMPUTING)
    prog = best.dept.isin(PROG_DEPTS) & ~best.course_code.isin(QUANT_COMPUTING)

    def area_avg(mask):
        return best[mask].groupby("student_id").points.mean()

    w = best.points * best.credit_hours
    feats = pd.DataFrame({
        "cgpa": w.groupby(best.student_id).sum() / best.groupby("student_id").credit_hours.sum(),
        "math_avg": area_avg(quant),
        "prog_avg": area_avg(prog),
        "hum_avg": area_avg(best.dept == "HUM"),
        "failed_courses": enr[enr.letter == "F"].groupby("student_id").size(),
        "avg_load": reg.groupby(["student_id", "academic_year", "term"]).credit_hours.sum()
                       .groupby("student_id").mean(),
    })
    feats["failed_courses"] = feats.failed_courses.fillna(0)
    feats = feats.loc[feats.index.intersection(keep)]
    feats = feats.fillna(feats.mean())
    # relative strengths: how much better/worse than the student's own average
    feats["math_strength"] = feats.math_avg - feats.cgpa
    feats["prog_strength"] = feats.prog_avg - feats.cgpa
    return feats


def choose_k(X: np.ndarray, k_range=range(2, 9), seed: int = 42) -> pd.DataFrame:
    rows = []
    for k in k_range:
        km = KMeans(n_clusters=k, n_init=10, random_state=seed).fit(X)
        rows.append({"k": k, "inertia": km.inertia_,
                     "silhouette": silhouette_score(X, km.labels_, sample_size=min(2000, len(X)),
                                                    random_state=seed)})
    return pd.DataFrame(rows)


def name_clusters(profile: pd.DataFrame) -> dict:
    """Readable names from cluster centroids (in original units)."""
    names = {}
    order = profile.cgpa.sort_values()
    names[order.index[0]] = "Struggling"
    names[order.index[-1]] = "High achievers"
    mean_cgpa = profile.cgpa.mean()
    for c in profile.index:
        if c in names:
            continue
        diff = profile.loc[c, "prog_strength"] - profile.loc[c, "math_strength"]
        if diff > 0.25:
            names[c] = "Programming-oriented"
        elif diff < -0.25:
            names[c] = "Math-oriented"
        else:
            names[c] = "Average" if profile.loc[c, "cgpa"] >= mean_cgpa else "Below average"
    seen: dict = {}
    for c in sorted(names, key=lambda c: -profile.loc[c, "cgpa"]):   # make names unique
        n = names[c]
        seen[n] = seen.get(n, 0) + 1
        if seen[n] > 1:
            names[c] = f"{n} ({seen[n]})"
    return names


def cluster_students(feats: pd.DataFrame, k: int, seed: int = 42) -> dict:
    scaler = StandardScaler()
    X = scaler.fit_transform(feats[FEATURES])
    km = KMeans(n_clusters=k, n_init=10, random_state=seed).fit(X)
    labels = pd.Series(km.labels_, index=feats.index, name="cluster")
    profile = feats[PROFILE_COLS + ["math_strength", "prog_strength"]].groupby(labels).mean()
    profile["students"] = labels.value_counts().sort_index()
    names = name_clusters(profile)
    pca = PCA(n_components=2, random_state=seed)
    xy = pca.fit_transform(X)
    points = pd.DataFrame({"pc1": xy[:, 0], "pc2": xy[:, 1], "cluster": labels.map(names).values},
                          index=feats.index)
    return {"labels": labels.map(names), "profile": profile.rename(index=names),
            "points": points, "silhouette": silhouette_score(X, km.labels_),
            "explained_variance": pca.explained_variance_ratio_}


def compare_with_truth(labels: pd.Series, truth: pd.DataFrame) -> float:
    t = truth.set_index("student_id").profile.reindex(labels.index)
    ok = t.notna()
    return adjusted_rand_score(t[ok], labels[ok])


# ──────────────────────────────────── Apriori (from scratch) ────────────────────────────────────
def outcome_transactions(enr: pd.DataFrame, min_share: float = 0.3) -> list[frozenset]:
    """One transaction per student; items like 'MATH102=Low' for common courses."""
    best = best_attempts(enr)
    n = best.student_id.nunique()
    common = best.course_code.value_counts()
    common = set(common[common >= min_share * n].index)
    best = best[best.course_code.isin(common)]

    def band(p):
        for minimum, name in BANDS:
            if p >= minimum:
                return name
        return "Low"

    items = best.course_code + "=" + best.points.map(band)
    return [frozenset(s) for s in items.groupby(best.student_id).apply(set)]


def apriori(transactions: list[frozenset], min_support: float = 0.08, max_len: int = 3) -> dict:
    """Level-wise Apriori: L1 -> C2 -> L2 -> ... with the downward-closure pruning."""
    n = len(transactions)
    tids: dict = {}
    for tid, t in enumerate(transactions):
        for item in t:
            tids.setdefault(item, set()).add(tid)
    current = {frozenset([i]): len(t) / n for i, t in tids.items() if len(t) / n >= min_support}
    frequent = dict(current)
    k = 2
    while current and k <= max_len:
        prev = list(current)
        candidates = set()
        for a, b in combinations(prev, 2):              # join step
            union = a | b
            if len(union) == k and all(frozenset(sub) in current        # prune step
                                       for sub in combinations(union, k - 1)):
                candidates.add(union)
        # support counting with transaction-id sets (count = size of the intersection)
        counts = {c: len(set.intersection(*(tids[i] for i in c))) for c in candidates}
        current = {s: c / n for s, c in counts.items() if c / n >= min_support}
        frequent.update(current)
        k += 1
    return frequent


def association_rules(frequent: dict, min_confidence: float = 0.6, min_lift: float = 1.2) -> pd.DataFrame:
    rows = []
    for itemset, support in frequent.items():
        if len(itemset) < 2:
            continue
        for r in range(1, len(itemset)):
            for ante in combinations(itemset, r):
                ante = frozenset(ante)
                cons = itemset - ante
                conf = support / frequent[ante]
                lift = conf / frequent[cons]
                if conf >= min_confidence and lift >= min_lift:
                    rows.append({"antecedent": ", ".join(sorted(ante)),
                                 "consequent": ", ".join(sorted(cons)),
                                 "support": support, "confidence": conf, "lift": lift})
    cols = ["antecedent", "consequent", "support", "confidence", "lift"]
    return pd.DataFrame(rows, columns=cols).sort_values(["lift", "confidence"], ascending=False)


# ─────────────────────────────────── PrefixSpan (from scratch) ───────────────────────────────────
def course_sequences(enr: pd.DataFrame, focus: list[str]) -> pd.Series:
    """Per student: ordered list of term itemsets. A retake is a separate item 'CODE (retake)'."""
    sub = enr[enr.course_code.isin(focus)].sort_values("term_index")
    item = np.where(sub.attempt > 1, sub.course_code + " (retake)", sub.course_code)
    sub = sub.assign(item=item)
    return sub.groupby("student_id").apply(
        lambda d: [frozenset(g.item) for _, g in d.groupby("term_index")])


def prefixspan(sequences: list[list[frozenset]], min_support: float = 0.1, max_len: int = 3) -> pd.DataFrame:
    """Sequential patterns <a -> b -> c>, each item in a strictly later term than the previous."""
    n = len(sequences)
    min_count = int(np.ceil(min_support * n))
    results = []

    def project(db, item):
        out = []
        for seq_id, seq, start in db:
            for pos in range(start, len(seq)):
                if item in seq[pos]:
                    out.append((seq_id, seq, pos + 1))
                    break
        return out

    def grow(prefix, db):
        counts: dict = {}
        for seq_id, seq, start in db:
            seen = set()
            for pos in range(start, len(seq)):
                seen |= seq[pos]
            for item in seen:
                counts[item] = counts.get(item, 0) + 1
        for item, count in counts.items():
            if count < min_count:
                continue
            pattern = prefix + [item]
            results.append((pattern, count / n))
            if len(pattern) < max_len:
                grow(pattern, project(db, item))

    grow([], [(i, s, 0) for i, s in enumerate(sequences)])
    return pd.DataFrame({"pattern": [" → ".join(p) for p, _ in results],
                         "length": [len(p) for p, _ in results],
                         "support": [s for _, s in results]})


def compare_sequence_groups(seqs: pd.Series, cgpa: pd.Series, min_support: float = 0.15,
                            max_len: int = 3) -> pd.DataFrame:
    """Frequent patterns in top-25% vs bottom-25% CGPA students, ranked by support difference."""
    cgpa = cgpa.reindex(seqs.index).dropna()
    hi_ids = cgpa[cgpa >= cgpa.quantile(0.75)].index
    lo_ids = cgpa[cgpa <= cgpa.quantile(0.25)].index
    hi = prefixspan(seqs.loc[hi_ids].tolist(), min_support, max_len).set_index("pattern")
    lo = prefixspan(seqs.loc[lo_ids].tolist(), min_support, max_len).set_index("pattern")
    both = hi[["support"]].join(lo[["support"]], how="outer", lsuffix="_high", rsuffix="_low").fillna(0)
    both["length"] = [p.count("→") + 1 for p in both.index]
    both["difference"] = both.support_high - both.support_low
    return both[both.length >= 2].reset_index().sort_values("difference")
