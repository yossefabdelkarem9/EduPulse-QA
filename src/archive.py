"""Module 1 — Electronic Quality Archive (text mining).

* Retrieval: Vector Space Model — TF-IDF vectors + cosine similarity.
* Classification: Multinomial Naive Bayes suggests the document type of an upload.
"""
from __future__ import annotations

import io
import re
import zipfile
from datetime import date

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS, TfidfVectorizer
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score
from sklearn.model_selection import StratifiedKFold, cross_val_predict
from sklearn.naive_bayes import MultinomialNB
from sklearn.pipeline import make_pipeline

from src import data_loader as dl
from src.constants import SURVEY_QUESTIONS

ARABIC_STOP = {"في", "من", "على", "الى", "عن", "مع", "هذا", "هذه", "ان", "او", "ما", "لا", "كل",
               "تم", "قد", "التي", "الذي", "و", "ثم", "بين", "عند", "كان", "هو", "هي"}
_DIACRITICS = re.compile(r"[ؗ-ًؚ-ْـ]")   # tashkeel + tatweel


def normalize(text: str) -> str:
    """Lowercase, normalize Arabic letter variants, drop diacritics and punctuation."""
    text = str(text).lower()
    text = _DIACRITICS.sub("", text)
    text = re.sub("[إأآ]", "ا", text)
    text = text.replace("ة", "ه").replace("ى", "ي")
    text = re.sub(r"[^\w\s]", " ", text)
    return re.sub(r"\s+", " ", text).strip()


STOP_WORDS = sorted({normalize(w) for w in set(ENGLISH_STOP_WORDS) | ARABIC_STOP})


def extract_text(file_name: str, data: bytes) -> str:
    """Extract plain text from TXT, PDF or DOCX bytes."""
    name = file_name.lower()
    if name.endswith(".pdf"):
        from pypdf import PdfReader
        reader = PdfReader(io.BytesIO(data))
        return "\n".join(page.extract_text() or "" for page in reader.pages)
    if name.endswith(".docx"):
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            xml = z.read("word/document.xml").decode("utf-8", errors="ignore")
        xml = re.sub(r"</w:p>", "\n", xml)
        return re.sub(r"<[^>]+>", "", xml)
    return data.decode("utf-8", errors="ignore")


def _vectorizer(**kw) -> TfidfVectorizer:
    return TfidfVectorizer(preprocessor=normalize, stop_words=STOP_WORDS, ngram_range=(1, 2),
                           sublinear_tf=True, token_pattern=r"(?u)\b\w\w+\b", **kw)


class Archive:
    """TF-IDF index over the archive (title + text)."""

    def __init__(self, docs: pd.DataFrame):
        self.docs = docs.reset_index(drop=True)
        corpus = (self.docs.title + " " + self.docs.title + " " + self.docs.text).tolist()
        self.vectorizer = _vectorizer(min_df=1)
        self.matrix = self.vectorizer.fit_transform(corpus)   # rows are L2-normalized
        self.classifier = make_pipeline(_vectorizer(min_df=2), MultinomialNB(alpha=0.3))
        self.classifier.fit(self.docs.text, self.docs.doc_type)   # body text only

    def search(self, query: str, filters: dict | None = None, k: int = 10) -> pd.DataFrame:
        filters = filters or {}
        mask = np.ones(len(self.docs), dtype=bool)
        for col, value in filters.items():
            if value not in (None, "", "All"):
                mask &= (self.docs[col] == value).to_numpy()
        if query.strip():
            scores = (self.matrix @ self.vectorizer.transform([query]).T).toarray().ravel()
            mask &= scores > 0
        else:
            scores = np.zeros(len(self.docs))
        result = self.docs[mask].assign(score=scores[mask])
        return result.sort_values(["score", "doc_id"], ascending=[False, True]).head(k)

    def similar(self, doc_id: str, k: int = 5) -> pd.DataFrame:
        i = int(self.docs.index[self.docs.doc_id == doc_id][0])
        scores = (self.matrix @ self.matrix[i].T).toarray().ravel()
        scores[i] = -1
        top = np.argsort(-scores)[:k]
        return self.docs.iloc[top].assign(score=scores[top])

    def keywords(self, doc_id: str, n: int = 8) -> list[str]:
        i = int(self.docs.index[self.docs.doc_id == doc_id][0])
        row = self.matrix[i].toarray().ravel()
        terms = self.vectorizer.get_feature_names_out()
        return [terms[j] for j in np.argsort(-row)[:n] if row[j] > 0]

    def suggest_type(self, text: str) -> tuple[str, float]:
        proba = self.classifier.predict_proba([text])[0]
        j = int(np.argmax(proba))
        return self.classifier.classes_[j], float(proba[j])


def evaluate_classifier(docs: pd.DataFrame) -> dict:
    """Stratified 5-fold cross-validation of the Naive Bayes document classifier."""
    X, y = docs.text, docs.doc_type      # titles name the type, so they are excluded
    model = make_pipeline(_vectorizer(min_df=2), MultinomialNB(alpha=0.3))
    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    pred = cross_val_predict(model, X, y, cv=cv)
    labels = sorted(y.unique())
    return {"accuracy": accuracy_score(y, pred), "macro_f1": f1_score(y, pred, average="macro"),
            "labels": labels, "confusion": confusion_matrix(y, pred, labels=labels)}


def evaluate_search(archive: Archive, n_queries: int = 15, seed: int = 42) -> dict:
    """Hit@5: query = '<type> <course name>'; a hit if a doc with that type & course is in top 5."""
    docs = archive.docs[archive.docs.course_code != ""]
    sample = docs.sample(n=min(n_queries, len(docs)), random_state=seed)
    names = dl.load_courses().set_index("course_code").name_en
    hits, rows = 0, []
    for d in sample.itertuples():
        query = f"{d.doc_type} {names[d.course_code]}"
        top = archive.search(query, k=5)
        hit = bool(((top.doc_type == d.doc_type) & (top.course_code == d.course_code)).any())
        hits += hit
        rows.append({"query": query, "hit": hit})
    return {"hit_at_5": hits / len(sample), "queries": pd.DataFrame(rows)}


def add_document(file_name: str, data: bytes, title: str, doc_type: str, department: str,
                 course_code: str, academic_year: str) -> str:
    """Save an uploaded document and its metadata into the archive."""
    docs = dl.load_documents()
    next_id = 1 + max([int(d[1:]) for d in docs.doc_id if str(d)[1:].isdigit()] or [0])
    doc_id = f"D{next_id:04d}"
    ext = file_name.rsplit(".", 1)[-1].lower() if "." in file_name else "txt"
    stored = f"{doc_id}.{ext}"
    dl.document_path(stored).write_bytes(data)
    text = extract_text(file_name, data)
    row = {"doc_id": doc_id, "title": title, "doc_type": doc_type, "department": department,
           "course_code": course_code, "academic_year": academic_year, "file_name": stored,
           "text": text, "uploaded_at": date.today().isoformat(), "source": "upload"}
    dl.save_documents(pd.concat([docs, pd.DataFrame([row])], ignore_index=True))
    return doc_id


def survey_summary(surveys: pd.DataFrame, course_code: str | None = None) -> pd.DataFrame:
    """Average score per question (1–5) for one course or all courses."""
    data = surveys if not course_code else surveys[surveys.course_code == course_code]
    qcols = [f"q{i + 1}" for i in range(len(SURVEY_QUESTIONS))]
    return pd.DataFrame({"question": SURVEY_QUESTIONS, "average": data[qcols].mean().values})
