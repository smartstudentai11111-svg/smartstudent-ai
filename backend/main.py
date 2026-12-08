"""SmartStudent AI - FastAPI application.

Run locally:
    .venv/Scripts/python.exe -m uvicorn backend.main:app --reload --port 8000

The API is served under /api; the dashboard is static HTML/CSS/JS mounted at /.
"""

from __future__ import annotations

import logging
import mimetypes
import threading
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

# Windows registries often miss these, so the static handler would fall back to
# text/plain and browsers would refuse to render the logo.
mimetypes.add_type("image/webp", ".webp")
mimetypes.add_type("image/avif", ".avif")
mimetypes.add_type("image/svg+xml", ".svg")

from . import config, database
from .ai.generator import AnswerGenerator
from .ai.llm import ChatLLM
from .ai.local_chat import LocalChat
from .ir.engine import IREngine
from .routers import admin
from .routers import auth as auth_router
from .routers import chat, community, documents, evaluation, location, search, system, tasks

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)-7s %(name)s: %(message)s",
)
log = logging.getLogger("smartstudent")


@asynccontextmanager
async def lifespan(app: FastAPI):
    counts = database.init_db()
    engine = IREngine(
        semantic_model=config.SEMANTIC_MODEL,
        cache_dir=str(config.CACHE_DIR),
        enable_semantic=config.ENABLE_SEMANTIC,
        alpha=config.HYBRID_ALPHA,
        bm25_k1=config.BM25_K1,
        bm25_b=config.BM25_B,
    )
    stats = engine.rebuild(database.list_all_documents(), database.list_all_tasks())
    app.state.engine = engine
    app.state.generator = AnswerGenerator(
        requested_mode=config.GENERATOR_MODE,
        model_name=config.ANSWER_MODEL,
        cache_dir=config.CACHE_DIR / "hf",
    )
    app.state.chat = ChatLLM()
    app.state.local_chat = LocalChat()
    app.state.evaluation = {}
    log.info(
        "Chat model: %s",
        (
            f"{app.state.chat.model} via {app.state.chat.base_url}"
            if app.state.chat.configured
            else (
                f"local {app.state.local_chat.model_name} (CPU)"
                if app.state.local_chat.enabled
                else "disabled (extractive fallback)"
            )
        ),
    )
    # Loading the local model takes a few seconds; do it off the request path.
    app.state.local_chat.warm()

    # Load the embedding model off the request path so the UI is usable at once.
    threading.Thread(target=engine.warm_semantic, name="semantic-warmup", daemon=True).start()

    log.info(
        "Ready: %d accounts, %d documents, %d tasks, %d index terms",
        counts.get("users", 0),
        counts["documents"],
        counts["tasks"],
        stats["index"]["vocabulary_terms"],
    )
    try:
        yield
    finally:
        log.info("Shutting down SmartStudent AI")


app = FastAPI(
    title="SmartStudent AI",
    version="1.0.0",
    description=(
        "Student life management with a measurable information retrieval core: "
        "manual inverted index, BM25, dense semantic retrieval and hybrid fusion."
    ),
    lifespan=lifespan,
)

if config.CORS_ORIGINS:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=config.CORS_ORIGINS,
        allow_methods=["GET", "POST", "PATCH", "DELETE"],
        allow_headers=["*"],
    )

app.include_router(auth_router.router)
app.include_router(admin.router)
app.include_router(system.router)
app.include_router(documents.router)
app.include_router(tasks.router)
app.include_router(search.router)
app.include_router(chat.router)
app.include_router(community.router)
app.include_router(evaluation.router)
app.include_router(location.router)

class NoCacheStaticFiles(StaticFiles):
    """Serve the dashboard with revalidation.

    Without a Cache-Control header Chromium heuristically caches ES modules, so
    after an update the browser keeps running the previous frontend. "no-cache"
    makes it revalidate with the ETag on every load: still a 304 when unchanged.
    """

    def file_response(self, full_path, stat_result, scope, status_code: int = 200):
        response = super().file_response(full_path, stat_result, scope, status_code)
        response.headers.setdefault("Cache-Control", "no-cache")
        return response


# The admin site lives outside the student frontend, at /admin.
ADMIN_DIR = config.FRONTEND_DIR / "admin"
if ADMIN_DIR.exists():
    app.mount("/admin", NoCacheStaticFiles(directory=ADMIN_DIR, html=True), name="admin")

# Static frontend last, so /api routes win.
app.mount(
    "/", NoCacheStaticFiles(directory=config.FRONTEND_DIR, html=True), name="frontend"
)
