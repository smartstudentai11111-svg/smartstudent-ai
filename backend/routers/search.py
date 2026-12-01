"""Smart search and grounded AI assistant endpoints.

Every retrieval call carries an ``owner_id`` filter, so a query can only rank
the signed-in account's documents and tasks even though one index is shared.
"""

from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, HTTPException

from .. import database
from ..ai.generator import AnswerGenerator, ContextDoc
from ..deps import get_current_user, get_engine, get_generator
from ..ir.engine import METHODS, IREngine
from ..models import AssistantRequest, SearchRequest

log = logging.getLogger(__name__)
router = APIRouter(prefix="/api", tags=["search"])


def _filters(request: SearchRequest, user_id: str) -> dict:
    filters = request.filters.model_dump() if request.filters else {}
    filters["owner_id"] = user_id
    return filters


def _run_search(engine: IREngine, request: SearchRequest, user_id: str) -> dict:
    try:
        return engine.search(
            query=request.query,
            method=request.method,
            top_k=request.top_k,
            alpha=request.alpha,
            fusion=request.fusion,
            filters=_filters(request, user_id),
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/search")
def search(
    payload: SearchRequest,
    engine: IREngine = Depends(get_engine),
    user: dict = Depends(get_current_user),
) -> dict:
    response = _run_search(engine, payload, user["user_id"])
    database.log_search(
        user["user_id"], payload.query, payload.method, payload.top_k, response["latency_ms"]
    )
    return response


@router.post("/search/compare")
def search_compare(
    payload: SearchRequest,
    engine: IREngine = Depends(get_engine),
    user: dict = Depends(get_current_user),
) -> dict:
    """Run every system on one query so the rankings can be inspected side by side."""
    methods = METHODS
    output = {}
    for method in methods:
        try:
            output[method] = engine.search(
                payload.query,
                method,
                payload.top_k,
                alpha=payload.alpha,
                filters=_filters(payload, user["user_id"]),
            )
        except ValueError as exc:  # pragma: no cover - method ids are internal
            raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"query": payload.query, "top_k": payload.top_k, "methods": output}


@router.post("/assistant")
def assistant(
    payload: AssistantRequest,
    engine: IREngine = Depends(get_engine),
    generator: AnswerGenerator = Depends(get_generator),
    user: dict = Depends(get_current_user),
) -> dict:
    retrieval = _run_search(engine, payload, user["user_id"])

    contexts: list[ContextDoc] = []
    for result in retrieval["results"]:
        record = engine.record(result["doc_id"])
        if record is None or record.owner_id != user["user_id"]:
            continue
        contexts.append(
            ContextDoc(
                doc_id=record.doc_id,
                title=record.title,
                content=record.body,
                category=record.category,
                course=record.course,
                due_date=record.due_date,
            )
        )

    answer = generator.generate(payload.query, contexts)
    database.log_search(
        user["user_id"],
        payload.query,
        f"assistant:{payload.method}",
        payload.top_k,
        retrieval["latency_ms"],
    )
    return {
        **answer,
        "question": payload.query,
        "retrieval": retrieval,
        "generator": generator.describe(),
    }
