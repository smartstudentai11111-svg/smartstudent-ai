"""Shared FastAPI dependencies and index-refresh helper."""

from __future__ import annotations

from fastapi import HTTPException, Request

from . import auth, config, database
from .ai.generator import AnswerGenerator
from .ai.llm import ChatLLM
from .ai.local_chat import LocalChat
from .ir.engine import IREngine


def get_engine(request: Request) -> IREngine:
    return request.app.state.engine


def get_generator(request: Request) -> AnswerGenerator:
    return request.app.state.generator


def get_chat(request: Request) -> ChatLLM:
    return request.app.state.chat


def get_local_chat(request: Request) -> LocalChat:
    return request.app.state.local_chat


def get_current_user(request: Request) -> dict:
    """Resolve the account from the session cookie, or stop with 401.

    Every data endpoint depends on this, and every query it feeds is filtered by
    the returned ``user_id``; the cookie is HttpOnly so scripts cannot read it.
    """
    token = request.cookies.get(config.SESSION_COOKIE)
    if not token:
        raise HTTPException(status_code=401, detail="Sign in to continue.")
    user = database.session_user(auth.token_digest(token))
    if user is None:
        raise HTTPException(status_code=401, detail="Your session expired. Please sign in again.")
    if user.get("is_banned"):
        database.delete_session(auth.token_digest(token))
        raise HTTPException(status_code=403, detail="This account has been suspended.")
    return user


def _cookie_user(request: Request, cookie: str) -> dict | None:
    token = request.cookies.get(cookie)
    if not token:
        return None
    user = database.session_user(auth.token_digest(token))
    if user is None:
        return None
    if user.get("is_banned"):
        database.delete_session(auth.token_digest(token))
        return None
    return user


def get_admin_session(request: Request) -> dict:
    """Resolve an admin from the admin cookie, or from a student session cookie."""
    user = _cookie_user(request, config.ADMIN_COOKIE) or _cookie_user(
        request, config.SESSION_COOKIE
    )
    if user is None:
        raise HTTPException(status_code=401, detail="Sign in to the admin site.")
    return user


def get_admin(request: Request) -> dict:
    """Any admin or the owner, without a permission check."""
    user = get_admin_session(request)
    if user.get("role") not in ("admin", "owner"):
        raise HTTPException(status_code=403, detail="Admin access only.")
    return user


def get_owner(request: Request) -> dict:
    user = get_admin_session(request)
    if user.get("role") != "owner":
        raise HTTPException(status_code=403, detail="Only the site owner can do this.")
    return user


def require_permission(name: str):
    """Dependency factory: admin with ``name`` permission, or the owner."""

    def dependency(request: Request) -> dict:
        user = get_admin_session(request)
        role = user.get("role")
        if role == "owner":
            return user
        if role != "admin":
            raise HTTPException(status_code=403, detail="Admin access only.")
        if not (user.get("permissions") or {}).get(name):
            raise HTTPException(status_code=403, detail=f"Your admin account lacks the '{name}' permission.")
        return user

    return dependency


def rebuild_index(engine: IREngine) -> dict:
    """Re-index documents and tasks after any write.

    The index is shared by all accounts and every search is filtered by owner,
    so one rebuild keeps every account's view correct. The prototype rebuilds
    the whole index (a few hundred rows is milliseconds); a production system
    would apply incremental updates instead.
    """
    engine.rebuild(database.list_all_documents(), database.list_all_tasks())
    return engine.stats()
