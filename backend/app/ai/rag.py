"""Hospital knowledge retrieval.

Character n-gram TF-IDF is used because Thai has no spaces between words, so word-based retrieval
would need a segmenter. It runs offline, costs nothing per query, and its behaviour is easy to test.
Retrieval is per-language, and a score threshold lets Medora say "I don't know" instead of guessing.
"""
import re
import threading
from dataclasses import dataclass
from pathlib import Path

from sklearn.feature_extraction.text import TfidfVectorizer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import HospitalFAQ

THAI = re.compile(r"[฀-๿]")
# Calibrated on 27 questions: on-topic scored 0.31 or higher, off-topic 0.29 or lower.
# Erring low-confidence means "I don't know", the safe direction.
MIN_SCORE = 0.30
RUNNER_UP_RATIO = 0.45


@dataclass
class Passage:
    title: str
    text: str
    source: str


def default_kb_dir() -> Path:
    configured = get_settings().knowledge_base_dir
    if configured:
        return Path(configured)
    return Path(__file__).resolve().parents[3] / "data" / "knowledge_base"


def load_document_sections(path: Path) -> list[Passage]:
    passages, title, lines = [], None, []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("## "):
            if title and lines:
                passages.append(Passage(title, " ".join(lines).strip(), path.stem))
            title, lines = line[3:].strip(), []
        elif title and line.strip():
            lines.append(line.strip())
    if title and lines:
        passages.append(Passage(title, " ".join(lines).strip(), path.stem))
    return passages


class Index:
    def __init__(self, passages: list[Passage]):
        self.passages = passages
        self.vectorizer = TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 4), sublinear_tf=True)
        self.matrix = self.vectorizer.fit_transform(
            [f"{p.title} {p.title} {p.text}" for p in passages])

    def search(self, query: str, k: int) -> list[tuple[float, Passage]]:
        scores = (self.matrix @ self.vectorizer.transform([query]).T).toarray().ravel()
        ranked = sorted(zip(scores, self.passages), key=lambda pair: -pair[0])[:k]
        return [(float(score), passage) for score, passage in ranked]


_lock = threading.Lock()
_indexes: dict[str, Index] = {}


def build(db: Session, kb_dir: Path | None = None) -> None:
    faqs = db.scalars(select(HospitalFAQ).where(HospitalFAQ.is_active)).all()
    directory = kb_dir or default_kb_dir()
    fresh: dict[str, Index] = {}
    for language in ("en", "th"):
        passages = [Passage(getattr(f, f"question_{language}"), getattr(f, f"answer_{language}"), f"faq:{f.category}") for f in faqs]
        for path in sorted(directory.glob(f"*.{language}.md")) if directory.exists() else []:
            passages.extend(load_document_sections(path))
        if passages:
            fresh[language] = Index(passages)
    with _lock:
        _indexes.clear()
        _indexes.update(fresh)


def search(db: Session, query: str, language: str | None = None, k: int = 3) -> list[dict]:
    if not _indexes:
        build(db)
    lang = "th" if THAI.search(query) else (language or "en")
    index = _indexes.get(lang) or _indexes.get("en")
    if index is None:
        return []
    hits = index.search(query, k)
    if not hits or hits[0][0] < MIN_SCORE:
        return []
    # The threshold gates the question as a whole. Close runners-up are kept for the model to weigh.
    return [{"title": p.title, "text": p.text, "source": p.source, "score": round(score, 3)}
            for score, p in hits if score >= hits[0][0] * RUNNER_UP_RATIO]
