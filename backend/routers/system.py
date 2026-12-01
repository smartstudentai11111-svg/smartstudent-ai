"""Dashboard, metadata and system-information endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from .. import config, database
from ..ai.generator import AnswerGenerator
from ..ai.llm import ChatLLM
from ..ai.local_chat import LocalChat
from ..deps import get_chat, get_current_user, get_engine, get_generator, get_local_chat
from ..ir.engine import IREngine

router = APIRouter(prefix="/api", tags=["system"])


@router.get("/health")
def health(engine: IREngine = Depends(get_engine)) -> dict:
    return {
        "status": "ok",
        "documents_indexed": engine.index.n_docs,
        "semantic_status": engine.semantic.status,
    }


@router.get("/dashboard")
def dashboard(user: dict = Depends(get_current_user)) -> dict:
    return database.dashboard_data(user["user_id"])


@router.get("/system/info")
def system_info(
    engine: IREngine = Depends(get_engine),
    generator: AnswerGenerator = Depends(get_generator),
    chat: ChatLLM = Depends(get_chat),
    local: LocalChat = Depends(get_local_chat),
    user: dict = Depends(get_current_user),
) -> dict:
    return {
        "engine": engine.stats(),
        "answer_generator": generator.describe(),
        "chat": {**chat.describe(), "local": local.describe()},
        "account": user,
        "database": {
            "documents": len(database.list_documents(user["user_id"], limit=10000)),
            "tasks": len(database.list_tasks(user["user_id"])),
            "path": str(config.DB_PATH),
        },
        "configuration": {
            "hybrid_alpha": config.HYBRID_ALPHA,
            "bm25_k1": config.BM25_K1,
            "bm25_b": config.BM25_B,
            "semantic_enabled": config.ENABLE_SEMANTIC,
            "max_upload_mb": round(config.MAX_UPLOAD_BYTES / (1024 * 1024), 1),
        },
    }


@router.get("/meta")
def meta(user: dict = Depends(get_current_user)) -> dict:
    documents = database.list_documents(user["user_id"], limit=10000)
    tasks = database.list_tasks(user["user_id"])
    courses = sorted(
        {
            item["course"]
            for item in [*documents, *tasks]
            if item.get("course")
        }
    )
    return {
        "categories": list(config.CATEGORIES),
        "courses": courses,
        "task_priorities": list(config.TASK_PRIORITIES),
        "task_categories": list(config.TASK_CATEGORIES),
        "methods": [
            {"id": "keyword", "label": "Keyword (baseline)", "description": "Boolean OR ranking by coordination level; no IDF or length normalisation."},
            {"id": "bm25", "label": "BM25", "description": "Okapi BM25 ranked retrieval (rank-bm25), k1 and b configurable."},
            {"id": "semantic", "label": "Semantic", "description": "MiniLM sentence embeddings, cosine similarity."},
            {"id": "hybrid", "label": "Hybrid", "description": "Weighted min-max fusion of BM25 and semantic scores (or reciprocal rank fusion)."},
        ],
        "document_count": len(documents),
        "task_count": len(tasks),
        "account": {"name": user["name"], "locale": user["locale"]},
    }
