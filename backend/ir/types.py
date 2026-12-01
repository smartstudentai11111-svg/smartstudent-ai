"""Shared result types for the retrieval layer."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class ScoredDoc:
    """One retrieval result before it is enriched with document metadata."""

    doc_id: str
    score: float
    matched_terms: list[str] = field(default_factory=list)
    lexical_score: float | None = None
    semantic_score: float | None = None


@dataclass
class DocumentRecord:
    """Canonical, retrieval-ready view of a document or a task."""

    doc_id: str
    title: str
    body: str
    category: str
    course: str | None = None
    author: str | None = None
    created_at: str | None = None
    due_date: str | None = None
    tags: list[str] = field(default_factory=list)
    source: str = "document"  # "document" | "task"
    owner_id: str | None = None  # account that owns the record; enforced by the engine

    def index_text(self) -> str:
        """Text indexed by every system.

        The title is included once. Including it twice (a common field-boost
        hack) was deliberately avoided because it would silently change BM25's
        term frequencies and make the comparison harder to explain.
        """
        return f"{self.title}. {self.body}"
