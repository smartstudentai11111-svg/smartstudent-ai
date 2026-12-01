"""Run the retrieval evaluation without starting the web server.

Usage:
    .venv/Scripts/python.exe scripts/evaluate.py
    .venv/Scripts/python.exe scripts/evaluate.py --methods bm25 hybrid --top-k 10
    .venv/Scripts/python.exe scripts/evaluate.py --no-semantic   # lexical-only run

Reports are written to reports/ (JSON + Markdown) and a summary is printed.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend import config, database  # noqa: E402
from backend.evaluation import runner  # noqa: E402
from backend.ir.engine import IREngine  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Evaluate SmartStudent AI retrieval systems.")
    parser.add_argument(
        "--methods",
        nargs="+",
        default=["keyword", "bm25", "semantic", "hybrid"],
        choices=["keyword", "bm25", "semantic", "hybrid"],
    )
    parser.add_argument("--top-k", type=int, default=5)
    parser.add_argument("--alpha", type=float, default=None, help="Hybrid fusion weight (0-1)")
    parser.add_argument("--fusion", default="weighted", choices=["weighted", "rrf"])
    parser.add_argument("--no-semantic", action="store_true", help="Skip the embedding model")
    args = parser.parse_args()

    database.init_db()
    engine = IREngine(
        semantic_model=config.SEMANTIC_MODEL,
        cache_dir=str(config.CACHE_DIR),
        enable_semantic=config.ENABLE_SEMANTIC and not args.no_semantic,
        alpha=args.alpha if args.alpha is not None else config.HYBRID_ALPHA,
        bm25_k1=config.BM25_K1,
        bm25_b=config.BM25_B,
    )
    engine.rebuild(database.list_documents(limit=10000), database.list_tasks())
    queries = runner.load_queries()

    result = runner.evaluate(
        engine,
        queries,
        methods=args.methods,
        top_k=args.top_k,
        alpha=args.alpha,
        fusion=args.fusion,
    )
    paths = runner.write_reports(result)

    k = args.top_k
    print(f"\nEvaluation over {len(queries)} queries (top {k})\n")
    header = f"{'system':10} {'P@'+str(k):>7} {'R@'+str(k):>7} {'NDCG@'+str(k):>8} {'MRR':>7} {'lat(ms)':>9}"
    print(header)
    print("-" * len(header))
    for name, stats in result["systems"].items():
        print(
            f"{name:10} {stats[f'precision@{k}_mean']:>7.4f} {stats[f'recall@{k}_mean']:>7.4f} "
            f"{stats[f'ndcg@{k}_mean']:>8.4f} {stats['mrr_mean']:>7.4f} "
            f"{stats['latency_mean_ms']:>9.2f}"
        )
    if result.get("warnings"):
        print("\nWarnings:")
        for warning in result["warnings"]:
            print(f"  - {warning}")
    print(f"\nJSON     : {paths['json']}")
    print(f"Markdown : {paths['markdown']}")
    print(json.dumps(result["hybrid_vs_bm25"], indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
