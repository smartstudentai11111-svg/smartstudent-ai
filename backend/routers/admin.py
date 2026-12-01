"""The admin site's API.

Every route needs a session belonging to an ``admin`` or the ``owner``, and the
permission that matches the section. Nothing here is reachable from the student
site's navigation, and ``/api/auth/register`` can only ever create a student.
"""

from __future__ import annotations

import logging
import shutil

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response

from .. import accounts, auth, config, database, mail

COMMUNITY_DIR = config.DATA_DIR / "community"
from ..deps import get_admin, get_owner, require_permission
from ..models import AdminCreate, AdminPermissions, LoginRequest, RoleUpdate, UsernameUpdate

log = logging.getLogger(__name__)
router = APIRouter(prefix="/api/admin", tags=["admin"])

users_read = require_permission("users")
admins_write = require_permission("admins")


def _target(user_id: str) -> dict:
    user = accounts.get(user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="No such account.")
    return user


@router.post("/login")
def admin_login(payload: LoginRequest, response: Response) -> dict:
    """Sign in to the admin site only; a student account is refused here."""
    user = database.authenticate(payload.email, payload.password)
    if user is None:
        raise HTTPException(status_code=401, detail="Email or password is incorrect.")
    if user.get("is_banned"):
        raise HTTPException(status_code=403, detail="This account is suspended.")
    if user.get("role") not in ("admin", "owner"):
        raise HTTPException(status_code=403, detail="This account is not an admin.")
    token = auth.new_session_token()
    database.create_session(user["user_id"], auth.token_digest(token))
    response.set_cookie(
        key=config.ADMIN_COOKIE,
        value=token,
        max_age=config.SESSION_DAYS * 24 * 3600,
        httponly=True,
        samesite="lax",
        secure=config.SECURE_COOKIES,
        path="/api/admin",
    )
    accounts.log_action(user["user_id"], "admin_login", user["user_id"], "admin site")
    return {"admin": user}


@router.post("/logout")
def admin_logout(request: Request, response: Response) -> dict:
    token = request.cookies.get(config.ADMIN_COOKIE)
    if token:
        database.delete_session(auth.token_digest(token))
    response.delete_cookie(config.ADMIN_COOKIE, path="/api/admin")
    return {"ok": True}


@router.get("/me")
def me(actor: dict = Depends(get_admin)) -> dict:
    return {
        "admin": actor,
        "permissions": accounts.clean_permissions(actor.get("permissions"))
        | (accounts.full_permissions() if actor.get("role") == "owner" else {}),
        "role": actor.get("role"),
    }


@router.get("/overview")
def overview(actor: dict = Depends(get_admin)) -> dict:
    """Everything the site knows, in one payload: the page shows no sections."""
    return {
        "stats": accounts.overview(),
        "mail": {"provider": mail.provider(), "from": mail.sender()},
        "recent_users": accounts.recent_users(6),
        "recent_actions": accounts.audit(limit=6),
    }


@router.get("/users")
def list_users(
    q: str | None = Query(default=None, max_length=100),
    limit: int = Query(default=200, ge=1, le=500),
    actor: dict = Depends(users_read),
) -> dict:
    return {"users": accounts.list_users(q, limit)}


@router.patch("/users/{user_id}/username")
def change_username(
    user_id: str, payload: UsernameUpdate, actor: dict = Depends(users_read)
) -> dict:
    """Only administrators can change a username after the student picked one."""
    _target(user_id)
    try:
        updated = accounts.set_username(user_id, payload.username or None)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    accounts.log_action(
        actor["user_id"], "set_username", user_id, updated.get("username") or "(empty)"
    )
    return {"ok": True, "user": updated}


@router.post("/users/{user_id}/role")
def set_role(user_id: str, payload: RoleUpdate, actor: dict = Depends(get_owner)) -> dict:
    user = _target(user_id)
    if user.get("role") == "owner":
        raise HTTPException(status_code=400, detail="The owner role cannot be changed here.")
    accounts.set_role(user_id, payload.role)
    accounts.log_action(actor["user_id"], "set_role", user_id, payload.role)
    return {"ok": True, "user": accounts.get(user_id)}


@router.get("/community/posts")
def admin_community_posts(
    q: str | None = Query(default=None, max_length=100),
    limit: int = Query(default=200, ge=1, le=500),
    actor: dict = Depends(get_admin),
) -> dict:
    posts = database.list_community_posts(q=q, limit=limit)
    return {"posts": posts}


@router.get("/community/posts/{post_id}")
def admin_community_post(post_id: str, actor: dict = Depends(get_admin)) -> dict:
    post = database.get_community_post(post_id)
    if post is None:
        raise HTTPException(status_code=404, detail="Post not found.")
    comments = database.list_community_comments(post_id)
    return {"post": post, "comments": comments}


@router.delete("/community/posts/{post_id}")
def admin_delete_community_post(post_id: str, actor: dict = Depends(get_admin)) -> dict:
    post = database.get_community_post(post_id)
    if post is None:
        raise HTTPException(status_code=404, detail="Post not found.")
    database.admin_delete_community_post(post_id)
    try:
        target_dir = COMMUNITY_DIR / post_id
        if target_dir.exists():
            shutil.rmtree(target_dir)
    except Exception:
        pass
    accounts.log_action(actor["user_id"], "delete_community_post", post_id, post.get("title"))
    return {"deleted": True}


@router.delete("/community/comments/{comment_id}")
def admin_delete_community_comment(comment_id: str, actor: dict = Depends(get_admin)) -> dict:
    comment = database.get_community_comment(comment_id)
    if comment is None:
        raise HTTPException(status_code=404, detail="Comment not found.")
    database.admin_delete_community_comment(comment_id)
    try:
        target_dir = COMMUNITY_DIR / comment["post_id"] / "comments" / comment_id
        if target_dir.exists():
            shutil.rmtree(target_dir)
    except Exception:
        pass
    accounts.log_action(actor["user_id"], "delete_community_comment", comment_id, comment.get("body", "")[:80])
    return {"deleted": True}


@router.get("/audit")
def audit(limit: int = Query(default=100, ge=1, le=500), actor: dict = Depends(admins_write)) -> dict:
    return {"actions": accounts.audit(limit)}


@router.get("/admins")
def list_admins(actor: dict = Depends(admins_write)) -> dict:
    people = [
        user
        for user in accounts.list_users(limit=500)
        if user.get("role") in ("admin", "owner")
    ]
    return {"admins": people}


@router.post("/admins", status_code=201)
def create_admin(payload: AdminCreate, actor: dict = Depends(admins_write)) -> dict:
    try:
        created = database.create_user(
            name=payload.name,
            email=payload.email,
            password=payload.password,
            role="admin",
            email_verified=True,
            created_by=actor["user_id"],
        )
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    permissions = accounts.set_permissions(created["user_id"], payload.permissions)
    accounts.log_action(actor["user_id"], "create_admin", created["user_id"], payload.email)
    log.info("Admin %s created by %s", created["user_id"], actor["user_id"])
    return {"admin": {**created, "permissions": permissions}}


@router.patch("/admins/{user_id}/permissions")
def set_permissions(
    user_id: str, payload: AdminPermissions, actor: dict = Depends(admins_write)
) -> dict:
    user = _target(user_id)
    if user.get("role") == "owner":
        raise HTTPException(status_code=400, detail="The owner already has every permission.")
    if user.get("role") != "admin":
        raise HTTPException(status_code=400, detail="That account is not an admin.")
    permissions = accounts.set_permissions(user_id, payload.permissions)
    accounts.log_action(actor["user_id"], "set_permissions", user_id, str(permissions))
    return {"ok": True, "permissions": permissions}
