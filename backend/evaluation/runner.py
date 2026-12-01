"""Evaluation runner.

Protocol (documented in docs/RESEARCH_METHOD.md):
1. the same 50-document collection and 12 task records are indexed for all systems;
2. the same 24 queries and the pre-written relevance judgments are used;
3. each system returns its top 5 documents, in order;
4. P@5, R@5, NDCG@5, MRR and wall-clock latency are recorded per query;
5. aggregate metrics are unweighted means over queries, and per-query rows are
   kept in the report so figures can be audited.

Latency is measured around the full search call (ranking + result enrichment)
after one warm-up query per system, so a one-off model load is not hidden inside
the reported mean; the model load time is reported separately.
"""

from __future__ import annotations

import json
import logging
import platform
import statistics
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Iterable, Mapping

from .. import config
from ..ir.engine import IREngine
from .metrics import compute_all

log = logging.getLogger(__name__)


def load_queries(path: Path | None = None) -> list[dict[str, Any]]:
    path = Path(path or config.EVAL_QUERIES)
    payload = json.loads(path.read_text(encoding="utf-8"))
    return payload["queries"]


def _mean(values: list[float]) -> float:
    return round(sum(values) / len(values), 4) if values else 0.0


def evaluate(
    engine: IREngine,
    queries: Iterable[dict[str, Any]],
    methods: Iterable[str] = ("keyword", "bm25", "semantic", "hybrid"),
    top_k: int = 5,
    alpha: float | None = None,
    fusion: str = "weighted",
    filters: dict[str, Any] | None = None,
) -> dict[str, Any]:
    queries = list(queries)
    methods = list(methods)
    started_at = datetime.now()
    rows: dict[str, list[dict[str, Any]]] = {method: [] for method in methods}
    warnings: list[str] = []

    # One warm-up query per method: model loading and first-query caches are
    # excluded from latency, but the fact is stated in the report.
    if queries:
        for method in methods:
            engine.search(
                queries[0]["query"],
                method=method,
                top_k=top_k,
                alpha=alpha,
                fusion=fusion,
                filters=filters,
            )

    for method in methods:
        for item in queries:
            qid = item["qid"]
            grades = item["qrels"]
            began = time.perf_counter()
            response = engine.search(
                item["query"],
                method=method,
                top_k=top_k,
                alpha=alpha,
                fusion=fusion,
                filters=filters,
            )
            latency_ms = round((time.perf_counter() - began) * 1000, 2)
            retrieved = [result["doc_id"] for result in response["results"]]
            metrics = compute_all(retrieved, grades, top_k)
            rows[method].append(
                {
                    "qid": qid,
                    "query": item["query"],
                    "query_type": item.get("query_type", "unspecified"),
                    "retrieved": retrieved,
                    "retrieved_titles": [result["title"] for result in response["results"]],
                    "relevant": sorted(
                        doc_id for doc_id, grade in grades.items() if grade > 0
                    ),
                    **metrics,
                    "latency_ms": latency_ms,
                    "notes": response.get("notes", []),
                }
            )
            for note in response.get("notes", []):
                if note not in warnings:
                    warnings.append(note)

    systems: dict[str, Any] = {}
    for method in methods:
        method_rows = rows[method]
        if not method_rows:
            continue
        latencies = [row["latency_ms"] for row in method_rows]
        systems[method] = {
            "queries": len(method_rows),
            f"precision@{top_k}_mean": _mean([row[f"precision@{top_k}"] for row in method_rows]),
            f"recall@{top_k}_mean": _mean([row[f"recall@{top_k}"] for row in method_rows]),
            f"ndcg@{top_k}_mean": _mean([row[f"ndcg@{top_k}"] for row in method_rows]),
            "mrr_mean": _mean([row["mrr"] for row in method_rows]),
            "latency_mean_ms": _mean(latencies),
            "latency_median_ms": round(statistics.median(latencies), 2),
            "latency_max_ms": max(latencies),
            "zero_result_queries": sum(1 for row in method_rows if not row["retrieved"]),
            "per_query": method_rows,
        }

    improvements: dict[str, Any] = {}
    if "hybrid" in systems and "bm25" in systems:
        for metric in (
            f"precision@{top_k}_mean",
            f"recall@{top_k}_mean",
            f"ndcg@{top_k}_mean",
            "mrr_mean",
        ):
            base = systems["bm25"][metric]
            hybrid = systems["hybrid"][metric]
            improvements[metric] = {
                "bm25": base,
                "hybrid": hybrid,
                "absolute_delta": round(hybrid - base, 4),
                "relative_percent": round(((hybrid - base) / base) * 100, 1) if base else None,
            }

    # Breakdown by query type: an aggregate mean can hide that lexical systems
    # win on known-item queries while semantic fusion helps on paraphrases.
    by_query_type: dict[str, dict[str, Any]] = {}
    for method in methods:
        for row in rows[method]:
            bucket = by_query_type.setdefault(row["query_type"], {})
            stats = bucket.setdefault(method, {"queries": 0, "_p": [], "_r": [], "_n": [], "_m": []})
            stats["queries"] += 1
            stats["_p"].append(row[f"precision@{top_k}"])
            stats["_r"].append(row[f"recall@{top_k}"])
            stats["_n"].append(row[f"ndcg@{top_k}"])
            stats["_m"].append(row["mrr"])
    for bucket in by_query_type.values():
        for stats in bucket.values():
            stats[f"precision@{top_k}_mean"] = _mean(stats.pop("_p"))
            stats[f"recall@{top_k}_mean"] = _mean(stats.pop("_r"))
            stats[f"ndcg@{top_k}_mean"] = _mean(stats.pop("_n"))
            stats["mrr_mean"] = _mean(stats.pop("_m"))

    return {
        "run_at": started_at.isoformat(timespec="seconds"),
        "top_k": top_k,
        "alpha": engine.alpha if alpha is None else alpha,
        "fusion": fusion,
        "systems": systems,
        "by_query_type": by_query_type,
        "hybrid_vs_bm25": improvements,
        "warnings": warnings,
        "environment": {
            "python": sys.version.split()[0],
            "platform": platform.platform(),
            "semantic_model": engine.semantic.model_name,
            "semantic_status": engine.semantic.status,
            "semantic_index_source": engine.semantic.last_index_source,
            "embedding_cache_seconds": round(engine.semantic.build_time_ms / 1000, 2),
            "answer_generator": config.GENERATOR_MODE,
            "hybrid_settings": engine.hybrid.settings() if engine.hybrid else {},
            "bm25_settings": engine.bm25.settings() if engine.bm25 else {},
            "index": engine.index.stats(),
            "preprocessing": {
                "stopwords": engine.preprocessor.stopword_source,
                "stemming": "Porter" if engine.preprocessor.use_stemming else "none",
            },
        },
        "query_set": {
            "queries": len(queries),
            "judgments": sum(len(q["qrels"]) for q in queries),
            "graded": True,
        },
    }


def _format_table(systems: Mapping[str, Any], top_k: int) -> str:
    header = (
        f"| System | P@{top_k} | R@{top_k} | NDCG@{top_k} | MRR | Mean latency (ms) | Median (ms) |\n"
        "| --- | --- | --- | --- | --- | --- | --- |\n"
    )
    lines = []
    for name, stats in systems.items():
        lines.append(
            f"| {name} | {stats[f'precision@{top_k}_mean']:.4f} | "
            f"{stats[f'recall@{top_k}_mean']:.4f} | {stats[f'ndcg@{top_k}_mean']:.4f} | "
            f"{stats['mrr_mean']:.4f} | {stats['latency_mean_ms']:.2f} | "
            f"{stats['latency_median_ms']:.2f} |"
        )
    return header + "\n".join(lines) + "\n"


def render_markdown(result: Mapping[str, Any]) -> str:
    top_k = result["top_k"]
    lines = [
        "# Retrieval evaluation report",
        "",
        f"- Run at: {result['run_at']}",
        f"- Cut-off: top {top_k}",
        f"- Hybrid fusion: {result['fusion']} (alpha = {result['alpha']})",
        f"- Queries: {result['query_set']['queries']} with "
        f"{result['query_set']['judgments']} graded relevance judgments",
        f"- Semantic model: {result['environment']['semantic_model']} "
        f"({result['environment']['semantic_status']})",
        f"- Python {result['environment']['python']} on {result['environment']['platform']}",
        "",
        "## Aggregate results",
        "",
        _format_table(result["systems"], top_k),
        "## Hybrid vs BM25",
        "",
    ]
    for metric, delta in result.get("hybrid_vs_bm25", {}).items():
        relative = delta["relative_percent"]
        relative_text = f"{relative:+.1f}%" if relative is not None else "n/a"
        lines.append(
            f"- {metric}: BM25 {delta['bm25']:.4f} -> hybrid {delta['hybrid']:.4f} "
            f"({delta['absolute_delta']:+.4f}, {relative_text})"
        )
    by_type = result.get("by_query_type") or {}
    if by_type:
        lines += ["", "## Results by query type", "", "| Query type | System | NDCG@%d | P@%d | MRR | Queries |" % (top_k, top_k), "| --- | --- | --- | --- | --- | --- |"]
        for query_type, bucket in by_type.items():
            for method, stats in bucket.items():
                lines.append(
                    f"| {query_type} | {method} | {stats[f'ndcg@{top_k}_mean']:.4f} | "
                    f"{stats[f'precision@{top_k}_mean']:.4f} | {stats['mrr_mean']:.4f} | {stats['queries']} |"
                )

    if result.get("warnings"):
        lines += ["", "## Warnings recorded during the run", ""]
        lines += [f"- {warning}" for warning in result["warnings"]]

    lines += ["", "## Per-query results", ""]
    for name, stats in result["systems"].items():
        lines += [f"### {name}", "", _format_table({name: stats}, top_k), ""]
        lines.append(
            f"| Query | P@{top_k} | R@{top_k} | NDCG@{top_k} | MRR | Latency (ms) | Retrieved (top 5) |"
        )
        lines.append("| --- | --- | --- | --- | --- | --- | --- |")
        for row in stats["per_query"]:
            retrieved = ", ".join(row["retrieved"]) or "(none)"
            lines.append(
                f"| {row['qid']} {row['query'][:70]} | {row[f'precision@{top_k}']:.3f} | "
                f"{row[f'recall@{top_k}']:.3f} | {row[f'ndcg@{top_k}']:.3f} | "
                f"{row['mrr']:.3f} | {row['latency_ms']:.1f} | {retrieved} |"
            )
        lines.append("")

    lines += [
        "## Interpretation notes",
        "",
        "- Metrics are unweighted means over the 24 queries; per-query values above are the",
        "  evidence behind every average.",
        "- Recall@5 is bounded by the number of judged relevant documents: Q04 has six relevant",
        "  documents and Q19 has one, so their maximum attainable R@5 is 0.833 and 1.0 respectively.",
        "- Latency excludes one warm-up query per system (model load and first-query caching).",
        "- The judgments were authored with the collection in hand and encode one assessor's",
        "  opinion; they are not a pooled, multi-assessor judgment set. See the limitations section.",
        "",
    ]
    return "\n".join(lines)


def write_reports(result: Mapping[str, Any], reports_dir: Path | None = None) -> dict[str, str]:
    reports_dir = Path(reports_dir or config.REPORTS_DIR)
    reports_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    json_path = reports_dir / f"evaluation_{stamp}.json"
    md_path = reports_dir / f"evaluation_{stamp}.md"
    json_path.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    markdown = render_markdown(result)
    md_path.write_text(markdown, encoding="utf-8")
    (reports_dir / "evaluation_latest.json").write_text(
        json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    (reports_dir / "evaluation_latest.md").write_text(markdown, encoding="utf-8")
    log.info("Wrote evaluation reports to %s", reports_dir)
    return {"json": str(json_path), "markdown": str(md_path)}
