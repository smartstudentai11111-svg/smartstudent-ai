"""System A: the traditional keyword-search baseline.

Semantics: OR over query terms (any match is a candidate), ranked by
*coordination level* - how many distinct query terms the document contains -
with total term frequency as a tie-breaker. This is the classic
boolean/coordination baseline described in Manning et al., Chapter 1 and 6.

It intentionally has no IDF, no document-length normalisation and no partial
credit for rare terms, so it is a genuinely weaker reference point for the
BM25 and hybrid systems rather than a straw man built to fail.
"""

from __future__ import annotations

from .inverted_index import InvertedIndex
from .preprocessing import Preprocessor
from .types import ScoredDoc


class KeywordSearcher:
    name = "keyword"

    def __init__(self, index: InvertedIndex) -> None:
        self.index = index

    def search(
        self, query: str, top_k: int = 10, allowed_doc_ids: set[str] | None = None
    ) -> list[ScoredDoc]:
        preprocessor: Preprocessor = self.index.preprocessor
        terms = list(dict.fromkeys(preprocessor.process_query(query)))
        if not terms:
            return []

        scores: dict[str, float] = {}
        matches: dict[str, set[str]] = {}
        tf_totals: dict[str, int] = {}
        for term in terms:
            for posting in self.index.postings_for(term):
                if allowed_doc_ids is not None and posting.doc_id not in allowed_doc_ids:
                    continue
                matches.setdefault(posting.doc_id, set()).add(term)
                tf_totals[posting.doc_id] = tf_totals.get(posting.doc_id, 0) + posting.tf

        for doc_id, matched in matches.items():
            # Coordination dominates; term frequency only breaks ties.
            scores[doc_id] = len(matched) + 0.001 * tf_totals[doc_id]

        ranked = sorted(scores.items(), key=lambda kv: (-kv[1], kv[0]))[:top_k]
        return [
            ScoredDoc(
                doc_id=doc_id,
                score=round(score, 4),
                matched_terms=sorted(matches[doc_id]),
                lexical_score=round(score, 4),
            )
            for doc_id, score in ranked
        ]
