"""Ranking metrics used to compare the retrieval systems.

All functions take the ranked list of retrieved document ids and a mapping
``doc_id -> graded relevance`` (2 = highly relevant, 1 = partially relevant,
0 or absent = not relevant).

* Precision@k  : relevant retrieved / k
* Recall@k     : relevant retrieved / all judged relevant
* NDCG@k       : DCG@k / IDCG@k with gain 2^rel - 1 and log2(rank + 1) discount
* MRR          : 1 / rank of the first relevant document (0 if none)

NDCG uses graded labels, so a system that puts a highly relevant document first
outscores one that puts a partially relevant document first.
"""

from __future__ import annotations

import math
from typing import Mapping, Sequence


def _relevant(grades: Mapping[str, int]) -> set[str]:
    return {doc_id for doc_id, grade in grades.items() if grade > 0}


def precision_at_k(retrieved: Sequence[str], grades: Mapping[str, int], k: int = 5) -> float:
    if k <= 0:
        return 0.0
    top_k = list(retrieved)[:k]
    if not top_k:
        return 0.0
    relevant = _relevant(grades)
    return sum(1 for doc_id in top_k if doc_id in relevant) / k


def recall_at_k(retrieved: Sequence[str], grades: Mapping[str, int], k: int = 5) -> float:
    relevant = _relevant(grades)
    if not relevant:
        return 0.0
    top_k = set(list(retrieved)[:k])
    return len(top_k & relevant) / len(relevant)


def dcg_at_k(retrieved: Sequence[str], grades: Mapping[str, int], k: int = 5) -> float:
    score = 0.0
    for rank, doc_id in enumerate(list(retrieved)[:k], start=1):
        grade = grades.get(doc_id, 0)
        if grade <= 0:
            continue
        score += (2**grade - 1) / math.log2(rank + 1)
    return score


def ndcg_at_k(retrieved: Sequence[str], grades: Mapping[str, int], k: int = 5) -> float:
    ideal_grades = sorted((g for g in grades.values() if g > 0), reverse=True)[:k]
    if not ideal_grades:
        return 0.0
    ideal = sum((2**grade - 1) / math.log2(rank + 1) for rank, grade in enumerate(ideal_grades, start=1))
    if ideal == 0:
        return 0.0
    return dcg_at_k(retrieved, grades, k) / ideal


def reciprocal_rank(retrieved: Sequence[str], grades: Mapping[str, int]) -> float:
    relevant = _relevant(grades)
    for rank, doc_id in enumerate(retrieved, start=1):
        if doc_id in relevant:
            return 1.0 / rank
    return 0.0


def compute_all(
    retrieved: Sequence[str], grades: Mapping[str, int], k: int = 5
) -> dict[str, float]:
    return {
        f"precision@{k}": round(precision_at_k(retrieved, grades, k), 4),
        f"recall@{k}": round(recall_at_k(retrieved, grades, k), 4),
        f"ndcg@{k}": round(ndcg_at_k(retrieved, grades, k), 4),
        "mrr": round(reciprocal_rank(retrieved, grades), 4),
    }
