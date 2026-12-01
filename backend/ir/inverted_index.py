"""A manually implemented inverted index.

Structure
---------
For every term the index stores a postings list: the documents that contain the
term, the term frequency in each document and the token positions. Positions
are not used by BM25 but make phrase queries and snippet highlighting possible,
and they are what distinguishes a real inverted index from a dictionary of
counts.

Construction
------------
    for each document:
        tokens = preprocessor.process(title + body)
        for position, token in enumerate(tokens):
            postings[token][doc_id].append(position)

Query processing
----------------
Only postings lists for query terms are touched. A single-term query costs
O(df(term)) rather than O(N) document scans, which is the core reason search
engines use this structure.
"""

from __future__ import annotations

import logging
import math
import time
from dataclasses import dataclass, field
from typing import Iterable, Sequence

from .preprocessing import Preprocessor
from .types import DocumentRecord

log = logging.getLogger(__name__)


@dataclass
class Posting:
    doc_id: str
    tf: int
    positions: tuple[int, ...]


@dataclass
class InvertedIndex:
    """In-memory inverted index with the auxiliary statistics BM25 needs."""

    preprocessor: Preprocessor = field(default_factory=Preprocessor)
    postings: dict[str, list[Posting]] = field(default_factory=dict)
    doc_lengths: dict[str, int] = field(default_factory=dict)
    doc_tokens: dict[str, list[str]] = field(default_factory=dict)
    documents: dict[str, DocumentRecord] = field(default_factory=dict)
    build_time_ms: float = 0.0

    def build(self, documents: Sequence[DocumentRecord]) -> None:
        started = time.perf_counter()
        self.postings = {}
        self.doc_lengths = {}
        self.doc_tokens = {}
        self.documents = {}

        for doc in documents:
            tokens = self.preprocessor.process(doc.index_text())
            self.documents[doc.doc_id] = doc
            self.doc_tokens[doc.doc_id] = tokens
            self.doc_lengths[doc.doc_id] = len(tokens)
            per_term: dict[str, list[int]] = {}
            for position, token in enumerate(tokens):
                per_term.setdefault(token, []).append(position)
            for term, positions in per_term.items():
                self.postings.setdefault(term, []).append(
                    Posting(doc.doc_id, len(positions), tuple(positions))
                )

        # Deterministic ordering makes results reproducible across rebuilds.
        for term in self.postings:
            self.postings[term].sort(key=lambda p: p.doc_id)

        self.build_time_ms = round((time.perf_counter() - started) * 1000, 2)
        log.info(
            "Inverted index built: %d docs, %d terms, %.2f ms",
            len(self.documents),
            len(self.postings),
            self.build_time_ms,
        )

    # -- lookups ---------------------------------------------------------
    @property
    def n_docs(self) -> int:
        return len(self.documents)

    @property
    def vocabulary_size(self) -> int:
        return len(self.postings)

    @property
    def avg_doc_length(self) -> float:
        if not self.doc_lengths:
            return 0.0
        return sum(self.doc_lengths.values()) / len(self.doc_lengths)

    def postings_for(self, term: str) -> list[Posting]:
        return self.postings.get(term, [])

    def doc_frequency(self, term: str) -> int:
        return len(self.postings.get(term, []))

    def vocabulary(self) -> Iterable[str]:
        return self.postings.keys()

    def idf(self, term: str, variant: str = "bm25") -> float:
        """IDF used for explanations in the UI.

        The BM25 variant is the Robertson/Sparck-Jones formula used by
        rank-bm25 (with its positive floor applied at ranking time); the
        "classic" variant is log(N / df) used by TF-IDF.
        """
        df = self.doc_frequency(term)
        n = self.n_docs
        if df == 0 or n == 0:
            return 0.0
        if variant == "classic":
            return math.log(n / df)
        return math.log((n - df + 0.5) / (df + 0.5) + 1.0)

    def stats(self) -> dict:
        return {
            "documents": self.n_docs,
            "vocabulary_terms": self.vocabulary_size,
            "postings": sum(len(p) for p in self.postings.values()),
            "avg_document_length": round(self.avg_doc_length, 2),
            "build_time_ms": self.build_time_ms,
        }
