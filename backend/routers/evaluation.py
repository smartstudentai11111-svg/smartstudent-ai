"""Research panel: run the retrieval systems on the judged query set.

The run is scoped to the signed-in account's own documents, and its reports are
written to a per-account folder so one account's report never overwrites or
exposes another's.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import FileResponse

from .. import config, database
from ..deps import get_current_user, get_engine, rebuild_index
from ..evaluation import runner
from ..ir.engine import IREngine
from ..models import EvaluationRequest

log = logging.getLogger(__name__)
router = APIRouter(prefix="/api/evaluation", tags=["evaluation"])


def _reports_dir(user_id: str) -> Path:
    return config.REPORTS_DIR / user_id


@router.get("/queries")
def evaluation_queries(user: dict = Depends(get_current_user)) -> dict:
    payload = json.loads(config.EVAL_QUERIES.read_text(encoding="utf-8"))
    queries = payload["queries"]
    return {
        "collection": payload.get("collection"),
        "grading_scale": payload.get("grading_scale"),
        "judged_by": payload.get("judged_by"),
        "count": len(queries),
        "queries": [
            {
                "qid": query["qid"],
                "query": query["query"],
                "query_type": query.get("query_type"),
                "relevant": sorted(
                    doc_id for doc_id, grade in query["qrels"].items() if grade > 0
                ),
                "judgments": query["qrels"],
                "rationale": query.get("rationale"),
            }
            for query in queries
        ],
    }


@router.post("/run")
def run_evaluation(
    payload: EvaluationRequest,
    request: Request,
    engine: IREngine = Depends(get_engine),
    user: dict = Depends(get_current_user),
) -> dict:
    queries = runner.load_queries()
    if payload.query_ids:
        wanted = set(payload.query_ids)
        queries = [query for query in queries if query["qid"] in wanted]
        if not queries:
            raise HTTPException(status_code=400, detail="None of the requested query ids exist.")

    # Evaluation must run against the current database contents, not a stale index.
    rebuild_index(engine)
    result = runner.evaluate(
        engine,
        queries,
        methods=payload.methods,
        top_k=payload.top_k,
        alpha=payload.alpha,
        filters={"owner_id": user["user_id"]},
    )
    paths = runner.write_reports(result, _reports_dir(user["user_id"]))
    result["reports"] = {
        "json": Path(paths["json"]).name,
        "markdown": Path(paths["markdown"]).name,
    }
    result["database"] = {
        "documents": len(database.list_documents(user["user_id"], limit=10000)),
        "tasks": len(database.list_tasks(user["user_id"])),
    }
    cache = getattr(request.app.state, "evaluation", None)
    if not isinstance(cache, dict):  # older state object
        cache = {}
        request.app.state.evaluation = cache
    cache[user["user_id"]] = result
    return result


@router.get("/latest")
def latest_evaluation(request: Request, user: dict = Depends(get_current_user)) -> dict:
    cache = getattr(request.app.state, "evaluation", None)
    if isinstance(cache, dict) and cache.get(user["user_id"]):
        return cache[user["user_id"]]
    path = _reports_dir(user["user_id"]) / "evaluation_latest.json"
    if not path.exists():
        return {"status": "not_run"}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {"status": "not_run"}


@router.get("/download")
def download_report(
    format: str = "markdown", user: dict = Depends(get_current_user)
) -> FileResponse:
    filename = "evaluation_latest.md" if format == "markdown" else "evaluation_latest.json"
    path = _reports_dir(user["user_id"]) / filename
    if not path.exists():
        raise HTTPException(status_code=404, detail="No evaluation report has been generated yet.")
    media = "text/markdown" if format == "markdown" else "application/json"
    return FileResponse(path, media_type=media, filename=filename)
