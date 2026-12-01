"""Facade over the four retrieval systems: index lifecycle, search, comparison.

Methods exposed
---------------
keyword  : coordination-level boolean baseline (System A)
bm25     : rank-bm25 Okapi ranking (System B)
semantic : MiniLM dense retrieval (component of System C)
hybrid   : BM25 + semantic fusion (System C)

The engine owns the single in-memory index for the process. Every write to the
document or task tables must call ``rebuild`` so search never serves stale data.
"""

from __future__ import annotations

import logging
import threading
import time
from typing import Any, Iterable, Sequence

from .bm25_search import BM25Searcher
from .hybrid_search import HybridSearcher
from .inverted_index import InvertedIndex
from .keyword_search import KeywordSearcher
from .preprocessing import Preprocessor
from .semantic_search import SemanticSearcher
from .types import DocumentRecord, ScoredDoc

log = logging.getLogger(__name__)

METHODS = ("keyword", "bm25", "semantic", "hybrid")


def task_to_record(task: dict[str, Any]) -> DocumentRecord:
    """Represent a task as a searchable document.

    Tasks live in their own table but must be retrievable ("Which tasks have
    deadlines this week?"), so they are projected into the same index with a
    ``T`` document id. Keeping the projection in one place stops the task text
    from drifting away from the indexed text.
    """
    status = "completed" if task.get("completed") else "open"
    body = (
        f"Task: {task['title']}. Course: {task.get('course') or 'general'}. "
        f"Category: {task.get('category') or 'general'}. Priority: {task.get('priority') or 'medium'}. "
        f"Due date: {task.get('due_date') or 'no deadline'}. Status: {status}. "
        f"Details: {task.get('description') or ''}"
    )
    return DocumentRecord(
        doc_id=task["task_id"],
        title=task["title"],
        body=body,
        category="task",
        course=task.get("course"),
        author=None,
        created_at=None,
        due_date=task.get("due_date"),
        tags=[],
        source="task",
        owner_id=task.get("user_id"),
    )


def document_to_record(doc: dict[str, Any]) -> DocumentRecord:
    return DocumentRecord(
        doc_id=doc["doc_id"],
        title=doc["title"],
        body=doc["body"],
        category=doc["category"],
        course=doc.get("course"),
        author=doc.get("author"),
        created_at=doc.get("created_at"),
        due_date=doc.get("due_date"),
        tags=list(doc.get("tags") or []),
        source="document",
        owner_id=doc.get("user_id"),
    )


def make_snippet(body: str, query: str, width: int = 260) -> str:
    """Return a body excerpt around the first literal query-word match."""
    if not body:
        return ""
    words = [w for w in query.lower().replace("?", " ").split() if len(w) >= 4]
    lowered = body.lower()
    position = -1
    for word in words:
        position = lowered.find(word)
        if position != -1:
            break
    if position == -1:
        snippet = body[:width]
    else:
        start = max(0, position - width // 3)
        snippet = body[start : start + width]
        if start > 0:
            snippet = "..." + snippet
    if len(snippet) >= width and body.find(snippet) + len(snippet) < len(body):
        snippet = snippet.rstrip() + "..."
    return snippet.strip()


class IREngine:
    """Thread-safe owner of the index and of the four retrievers."""

    def __init__(
        self,
        semantic_model: str = "sentence-transformers/all-MiniLM-L6-v2",
        cache_dir: str | None = None,
        enable_semantic: bool = True,
        alpha: float = 0.5,
        bm25_k1: float = 1.5,
        bm25_b: float = 0.75,
    ) -> None:
        self.preprocessor = Preprocessor()
        self.index = InvertedIndex(self.preprocessor)
        self.keyword = KeywordSearcher(self.index)
        self.bm25: BM25Searcher | None = None
        self.semantic = SemanticSearcher(
            model_name=semantic_model,
            cache_dir=cache_dir,
            enabled=enable_semantic,
            preprocessor=self.preprocessor,
        )
        self.hybrid: HybridSearcher | None = None
        self.alpha = alpha
        self.bm25_k1 = bm25_k1
        self.bm25_b = bm25_b
        self._records: list[DocumentRecord] = []
        self._lock = threading.RLock()
        self.last_build: dict[str, Any] = {}

    # -- index lifecycle -------------------------------------------------
    def rebuild(self, documents: Sequence[dict], tasks: Sequence[dict]) -> dict:
        """Rebuild lexical + BM25 indexes; reuse a cached dense matrix if valid."""
        records = [document_to_record(d) for d in documents] + [
            task_to_record(t) for t in tasks
        ]
        records.sort(key=lambda r: r.doc_id)
        started = time.perf_counter()
        with self._lock:
            self._records = records
            self.index.build(records)
            self.keyword = KeywordSearcher(self.index)
            self.bm25 = BM25Searcher(self.index, k1=self.bm25_k1, b=self.bm25_b)
            self.hybrid = HybridSearcher(self.bm25, self.semantic, alpha=self.alpha)
            self.last_build = {
                "documents": len(documents),
                "tasks": len(tasks),
                "total_records": len(records),
                "latency_ms": round((time.perf_counter() - started) * 1000, 2),
            }
        if self.semantic.available:
            # The model is already in memory, so this only encodes changed docs.
            self.semantic.build(records, self.index.doc_tokens)
        return self.stats()

    def warm_semantic(self) -> dict:
        """Load the model and encode the corpus. Intended for a background thread."""
        with self._lock:
            self.semantic.build(self._records, self.index.doc_tokens)
            return self.semantic.metadata()

    def _ensure_semantic(self) -> bool:
        with self._lock:
            if self.semantic.available and self.semantic._matrix is not None:  # noqa: SLF001
                return True
            return self.semantic.build(self._records, self.index.doc_tokens)

    # -- search ----------------------------------------------------------
    def _allowed_ids(self, filters: dict[str, Any] | None) -> set[str] | None:
        if not filters:
            return None
        category = filters.get("category")
        course = filters.get("course")
        due_before = filters.get("due_before")
        include_tasks = filters.get("include_tasks", True)
        owner = filters.get("owner_id")
        if not any([category, course, due_before, include_tasks is False, owner]):
            return None
        allowed: set[str] = set()
        for record in self._records:
            if owner and record.owner_id != owner:
                continue
            if not include_tasks and record.source == "task":
                continue
            if category and record.category != category:
                continue
            if course and (record.course or "").upper() != str(course).upper():
                continue
            if due_before and (record.due_date is None or record.due_date > due_before):
                continue
            allowed.add(record.doc_id)
        return allowed

    def _enrich(self, result: ScoredDoc, method: str, query: str) -> dict:
        record = self.index.documents.get(result.doc_id)
        scores: dict[str, float | None] = {}
        if method == "hybrid":
            scores = {
                "final": result.score,
                "lexical_normalised": result.lexical_score,
                "semantic_normalised": result.semantic_score,
            }
        elif method == "bm25":
            scores = {"bm25": result.score}
        elif method == "semantic":
            scores = {"cosine_similarity": result.score}
        else:
            scores = {"coordination": result.score}
        return {
            "doc_id": result.doc_id,
            "title": record.title if record else result.doc_id,
            "category": record.category if record else "unknown",
            "course": record.course if record else None,
            "author": record.author if record else None,
            "due_date": record.due_date if record else None,
            "created_at": record.created_at if record else None,
            "tags": record.tags if record else [],
            "source": record.source if record else "document",
            "score": result.score,
            "score_details": scores,
            "matched_terms": result.matched_terms,
            "snippet": make_snippet(record.body, query) if record else "",
            "body_length": len(record.body) if record else 0,
        }

    def search(
        self,
        query: str,
        method: str = "hybrid",
        top_k: int = 10,
        alpha: float | None = None,
        fusion: str = "weighted",
        filters: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        if method not in METHODS:
            raise ValueError(f"Unknown retrieval method '{method}'. Choose from {METHODS}.")
        started = time.perf_counter()
        allowed = self._allowed_ids(filters)
        notes: list[str] = []
        info: dict[str, Any] = {}

        if method == "keyword":
            results = self.keyword.search(query, top_k, allowed)
        elif method == "bm25":
            assert self.bm25 is not None
            results = self.bm25.search(query, top_k, allowed)
            info = self.bm25.settings()
        elif method == "semantic":
            if self._ensure_semantic():
                results = self.semantic.search(query, top_k, allowed)
            else:
                results = []
                notes.append(
                    "Semantic retrieval is unavailable: "
                    + (self.semantic.error or "the embedding model is not loaded.")
                )
        else:  # hybrid
            semantic_ready = self._ensure_semantic()
            if not semantic_ready:
                notes.append(
                    "Semantic component unavailable, so hybrid ranking degraded to BM25: "
                    + (self.semantic.error or "model not loaded.")
                )
            assert self.hybrid is not None
            results, info = self.hybrid.search(
                query, top_k, allowed, alpha=alpha, fusion=fusion
            )
            if not semantic_ready:
                info["degraded"] = True

        latency_ms = round((time.perf_counter() - started) * 1000, 2)
        return {
            "query": query,
            "method": method,
            "top_k": top_k,
            "results": [self._enrich(r, method, query) for r in results],
            "result_count": len(results),
            "latency_ms": latency_ms,
            "notes": notes,
            "method_details": info,
            "filters": filters or {},
        }

    def compare(
        self, query: str, top_k: int = 5, alpha: float | None = None
    ) -> dict[str, Any]:
        """Run every system on the same query, for the research panel."""
        output = {method: self.search(query, method, top_k, alpha=alpha) for method in METHODS}
        return output

    # -- introspection ---------------------------------------------------
    def stats(self) -> dict[str, Any]:
        return {
            "index": self.index.stats(),
            "bm25": self.bm25.settings() if self.bm25 else {},
            "hybrid": self.hybrid.settings() if self.hybrid else {},
            "semantic": self.semantic.metadata(),
            "preprocessing": {
                "stopword_source": self.preprocessor.stopword_source,
                "stemmer": "Porter" if self.preprocessor.use_stemming else None,
                "stopwords": self.preprocessor.use_stopwords,
            },
            "last_build": self.last_build,
        }

    def record(self, doc_id: str) -> DocumentRecord | None:
        return self.index.documents.get(doc_id)

    def records(self) -> Iterable[DocumentRecord]:
        return self._records

    def document_frequency(self, term: str) -> int:
        return self.index.doc_frequency(self.preprocessor.stem(term))
