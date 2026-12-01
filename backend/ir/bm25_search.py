"""System B: BM25 ranked retrieval using the ``rank-bm25`` library.

BM25 score for query Q and document D:

    score(D, Q) = sum over t in Q of
        IDF(t) * (tf(t, D) * (k1 + 1)) / (tf(t, D) + k1 * (1 - b + b * |D| / avgdl))

``k1`` controls term-frequency saturation and ``b`` the strength of document
length normalisation. Both are exposed so the research panel can run a sweep.

The library's IDF is log((N - df + 0.5) / (df + 0.5) + 1), which stays
positive for very frequent terms (unlike the bare Robertson-Sparck Jones form)
and therefore cannot produce documents that are penalised for matching.
"""

from __future__ import annotations

import logging

from rank_bm25 import BM25Okapi

from .inverted_index import InvertedIndex
from .preprocessing import Preprocessor
from .types import ScoredDoc

log = logging.getLogger(__name__)


class BM25Searcher:
    name = "bm25"

    def __init__(
        self, index: InvertedIndex, k1: float = 1.5, b: float = 0.75
    ) -> None:
        self.index = index
        self.k1 = k1
        self.b = b
        self._doc_ids: list[str] = []
        self._bm25: BM25Okapi | None = None
        self.build()

    def build(self) -> None:
        self._doc_ids = sorted(self.index.doc_tokens.keys())
        corpus = [self.index.doc_tokens[doc_id] for doc_id in self._doc_ids]
        # rank-bm25 divides by the mean document length, so guard the empty case.
        self._bm25 = BM25Okapi(corpus, k1=self.k1, b=self.b) if corpus else None
        log.info("BM25 built over %d documents (k1=%.2f, b=%.2f)", len(corpus), self.k1, self.b)

    def search(
        self, query: str, top_k: int = 10, allowed_doc_ids: set[str] | None = None
    ) -> list[ScoredDoc]:
        if self._bm25 is None:
            return []
        preprocessor: Preprocessor = self.index.preprocessor
        terms = preprocessor.process_query(query)
        if not terms:
            return []

        scores = self._bm25.get_scores(terms)
        candidates = [
            (doc_id, float(score))
            for doc_id, score in zip(self._doc_ids, scores)
            if score > 0 and (allowed_doc_ids is None or doc_id in allowed_doc_ids)
        ]
        candidates.sort(key=lambda item: (-item[1], item[0]))

        results = []
        for doc_id, score in candidates[:top_k]:
            doc_terms = set(self.index.doc_tokens.get(doc_id, []))
            results.append(
                ScoredDoc(
                    doc_id=doc_id,
                    score=round(score, 4),
                    matched_terms=sorted({t for t in terms if t in doc_terms}),
                    lexical_score=round(score, 4),
                )
            )
        return results

    def settings(self) -> dict:
        return {"implementation": "rank-bm25 BM25Okapi", "k1": self.k1, "b": self.b}
