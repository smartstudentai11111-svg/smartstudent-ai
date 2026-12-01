"""System C (part 2): hybrid retrieval combining BM25 and semantic scores.

Two fusion methods are implemented, both documented and selectable:

1. Weighted min-max fusion (default)
   Each retriever's scores are min-max normalised over its own candidate list,
   then combined:

       final(d) = alpha * semantic_norm(d) + (1 - alpha) * lexical_norm(d)

   ``alpha = 0.5`` weights the two signals equally. Candidates are the union of
   both retrievers' top ``candidate_k`` documents, so a document found by only
   one retriever can still be ranked.

2. Reciprocal rank fusion (RRF)
       final(d) = sum over retrievers r of 1 / (k + rank_r(d)),  k = 60
   Rank-based fusion avoids comparing scores that live on different scales and
   is a standard, parameter-light baseline.

Limitations (reported in the UI and docs):
* min-max normalisation uses the retrieved candidates only, so the best
  candidate always receives 1.0 from its retriever;
* alpha is a hyper-parameter tuned by inspection on this collection, not by a
  held-out search, so the tune may overfit the 24 evaluation queries;
* if the semantic model is unavailable the hybrid degrades to BM25 ordering and
  reports ``degraded = True`` instead of pretending to be hybrid.
"""

from __future__ import annotations

import logging

from .bm25_search import BM25Searcher
from .semantic_search import SemanticSearcher
from .types import ScoredDoc

log = logging.getLogger(__name__)


def _min_max(values: dict[str, float]) -> dict[str, float]:
    if not values:
        return {}
    low = min(values.values())
    high = max(values.values())
    if high - low < 1e-9:
        return {doc_id: 1.0 for doc_id in values}
    return {doc_id: (score - low) / (high - low) for doc_id, score in values.items()}


class HybridSearcher:
    name = "hybrid"

    def __init__(
        self,
        lexical: BM25Searcher,
        semantic: SemanticSearcher,
        alpha: float = 0.5,
        candidate_k: int = 50,
        rrf_k: int = 60,
    ) -> None:
        self.lexical = lexical
        self.semantic = semantic
        self.alpha = alpha
        self.candidate_k = candidate_k
        self.rrf_k = rrf_k

    def search(
        self,
        query: str,
        top_k: int = 10,
        allowed_doc_ids: set[str] | None = None,
        alpha: float | None = None,
        fusion: str = "weighted",
    ) -> tuple[list[ScoredDoc], dict]:
        alpha = self.alpha if alpha is None else max(0.0, min(1.0, alpha))
        candidate_k = max(self.candidate_k, top_k)

        lexical_results = self.lexical.search(query, candidate_k, allowed_doc_ids)
        semantic_results = self.semantic.search(query, candidate_k, allowed_doc_ids)

        info = {
            "alpha": alpha,
            "fusion": fusion,
            "candidate_k": candidate_k,
            "lexical_candidates": len(lexical_results),
            "semantic_candidates": len(semantic_results),
            "degraded": not semantic_results,
            "note": None,
        }

        if not semantic_results:
            # No dense signal available: fall back to lexical ranking but say so.
            info["note"] = (
                "Semantic retriever returned no results (model unavailable or query empty); "
                "hybrid ranking degraded to BM25 ordering."
            )
            return (
                [
                    ScoredDoc(
                        doc_id=r.doc_id,
                        score=r.score,
                        matched_terms=r.matched_terms,
                        lexical_score=r.lexical_score,
                        semantic_score=None,
                    )
                    for r in lexical_results[:top_k]
                ],
                info,
            )

        if fusion == "rrf":
            final: dict[str, float] = {}
            ranks: dict[str, dict[str, int]] = {}
            for label, results in (("lexical", lexical_results), ("semantic", semantic_results)):
                for rank, result in enumerate(results, start=1):
                    final[result.doc_id] = final.get(result.doc_id, 0.0) + 1.0 / (
                        self.rrf_k + rank
                    )
                    ranks.setdefault(result.doc_id, {})[label] = rank
            ordered = sorted(final.items(), key=lambda kv: (-kv[1], kv[0]))[:top_k]
            payload = []
            for doc_id, score in ordered:
                payload.append(
                    ScoredDoc(
                        doc_id=doc_id,
                        score=round(score, 5),
                        matched_terms=[],
                        lexical_score=None,
                        semantic_score=None,
                    )
                )
            info["ranks"] = ranks
            return payload, info

        # Weighted min-max fusion over the union of candidates.
        lexical_scores = {r.doc_id: r.score for r in lexical_results}
        semantic_scores = {r.doc_id: r.score for r in semantic_results}
        lexical_norm = _min_max(lexical_scores)
        semantic_norm = _min_max(semantic_scores)

        combined: dict[str, ScoredDoc] = {}
        matched_by_doc = {r.doc_id: r.matched_terms for r in lexical_results}
        for doc_id in set(lexical_scores) | set(semantic_scores):
            lex = lexical_norm.get(doc_id, 0.0)
            sem = semantic_norm.get(doc_id, 0.0)
            combined[doc_id] = ScoredDoc(
                doc_id=doc_id,
                score=round(alpha * sem + (1 - alpha) * lex, 5),
                matched_terms=matched_by_doc.get(doc_id, []),
                lexical_score=round(lex, 4),
                semantic_score=round(sem, 4),
            )

        ordered = sorted(combined.values(), key=lambda r: (-r.score, r.doc_id))[:top_k]
        info["lexical_raw"] = {k: round(v, 4) for k, v in lexical_scores.items()}
        info["semantic_raw"] = {k: round(v, 4) for k, v in semantic_scores.items()}
        return ordered, info

    def settings(self) -> dict:
        return {
            "alpha_default": self.alpha,
            "fusion_default": "weighted",
            "candidate_k": self.candidate_k,
            "rrf_k": self.rrf_k,
        }
