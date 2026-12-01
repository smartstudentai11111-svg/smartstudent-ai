"""Community forum: posts and comments for study discussion."""

from __future__ import annotations

import logging
import shutil
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse

from .. import config, database
from ..deps import get_current_user

log = logging.getLogger(__name__)
router = APIRouter(prefix="/api/community", tags=["community"])

COMMUNITY_DIR = config.DATA_DIR / "community"


@router.get("/posts")
def list_posts(
    course: str | None = None,
    q: str | None = None,
    limit: int = 100,
    user: dict = Depends(get_current_user),
) -> dict:
    posts = database.list_community_posts(course=course, q=q, limit=limit)
    return {"posts": posts}


@router.post("/posts", status_code=201)
async def create_post(
    title: str = Form(...),
    body: str = Form(...),
    course: str | None = Form(default=None),
    file: UploadFile | None = File(default=None),
    user: dict = Depends(get_current_user),
) -> dict:
    title = title.strip()
    body = body.strip()
    if not title or not body:
        raise HTTPException(status_code=422, detail="Title and body are required.")
    if len(title) > 200:
        raise HTTPException(status_code=422, detail="Title is too long.")
    if len(body) > 10000:
        raise HTTPException(status_code=422, detail="Body is too long.")

    attachment_path = None
    attachment_name = None
    if file is not None and file.filename:
        filename = file.filename
        suffix = Path(filename).suffix.lower()
        allowed = {".txt", ".md", ".text", ".pdf", ".png", ".jpg", ".jpeg", ".webp", ".gif"}
        if suffix not in allowed:
            raise HTTPException(status_code=415, detail="Unsupported file type.")
        data = await file.read(config.MAX_UPLOAD_BYTES + 1)
        if len(data) > config.MAX_UPLOAD_BYTES:
            raise HTTPException(status_code=413, detail="File is too large.")
        if not data:
            raise HTTPException(status_code=422, detail="Empty file.")
        post_id = database.next_community_post_id()
        target_dir = COMMUNITY_DIR / post_id
        target_dir.mkdir(parents=True, exist_ok=True)
        safe_name = Path(filename).name
        target = target_dir / safe_name
        target.write_bytes(data)
        attachment_path = target.relative_to(config.BASE_DIR).as_posix()
        attachment_name = safe_name
        post = database.create_community_post(
            user["user_id"],
            {
                "title": title,
                "body": body,
                "course": (course or "").strip() or None,
                "attachment_path": attachment_path,
                "attachment_name": attachment_name,
            },
            post_id=post_id,
        )
    else:
        post = database.create_community_post(
            user["user_id"],
            {
                "title": title,
                "body": body,
                "course": (course or "").strip() or None,
                "attachment_path": None,
                "attachment_name": None,
            },
        )
    return post


@router.get("/posts/{post_id}")
def get_post(post_id: str, user: dict = Depends(get_current_user)) -> dict:
    post = database.get_community_post(post_id)
    if post is None:
        raise HTTPException(status_code=404, detail="Post not found.")
    comments = database.list_community_comments(post_id)
    return {"post": post, "comments": comments}


@router.post("/posts/{post_id}/comments", status_code=201)
async def add_comment(
    post_id: str,
    body: str = Form(...),
    file: UploadFile | None = File(default=None),
    user: dict = Depends(get_current_user),
) -> dict:
    body = body.strip()
    has_file = bool(file is not None and file.filename)
    if not body and not has_file:
        raise HTTPException(status_code=422, detail="Comment cannot be empty.")
    if len(body) > 2000:
        raise HTTPException(status_code=422, detail="Comment is too long.")
    if database.get_community_post(post_id) is None:
        raise HTTPException(status_code=404, detail="Post not found.")

    comment_id = database.next_community_comment_id()
    attachment_path = None
    attachment_name = None
    if file is not None and file.filename:
        filename = file.filename
        suffix = Path(filename).suffix.lower()
        allowed = {".txt", ".md", ".text", ".pdf", ".png", ".jpg", ".jpeg", ".webp", ".gif"}
        if suffix not in allowed:
            raise HTTPException(status_code=415, detail="Unsupported file type.")
        data = await file.read(config.MAX_UPLOAD_BYTES + 1)
        if len(data) > config.MAX_UPLOAD_BYTES:
            raise HTTPException(status_code=413, detail="File is too large.")
        if not data:
            raise HTTPException(status_code=422, detail="Empty file.")
        target_dir = COMMUNITY_DIR / post_id / "comments" / comment_id
        target_dir.mkdir(parents=True, exist_ok=True)
        safe_name = Path(filename).name
        target = target_dir / safe_name
        target.write_bytes(data)
        attachment_path = target.relative_to(config.BASE_DIR).as_posix()
        attachment_name = safe_name

    comment = database.create_community_comment(
        user["user_id"],
        post_id,
        body,
        attachment_path=attachment_path,
        attachment_name=attachment_name,
        comment_id=comment_id,
    )
    if comment is None:
        raise HTTPException(status_code=404, detail="Post not found.")
    return comment


@router.delete("/posts/{post_id}")
def delete_post(post_id: str, user: dict = Depends(get_current_user)) -> dict:
    post = database.get_community_post(post_id)
    if post is None or post.get("user_id") != user["user_id"]:
        raise HTTPException(status_code=404, detail="Post not found or not yours.")
    if not database.delete_community_post(user["user_id"], post_id):
        raise HTTPException(status_code=404, detail="Post not found or not yours.")
    try:
        target_dir = COMMUNITY_DIR / post_id
        if target_dir.exists():
            shutil.rmtree(target_dir)
    except Exception:
        pass
    return {"deleted": True}


@router.delete("/comments/{comment_id}")
def delete_comment(comment_id: str, user: dict = Depends(get_current_user)) -> dict:
    comment = database.get_community_comment(comment_id)
    if comment is None or comment.get("user_id") != user["user_id"]:
        raise HTTPException(status_code=404, detail="Comment not found or not yours.")
    if not database.delete_community_comment(user["user_id"], comment_id):
        raise HTTPException(status_code=404, detail="Comment not found or not yours.")
    try:
        target_dir = COMMUNITY_DIR / comment["post_id"] / "comments" / comment_id
        if target_dir.exists():
            shutil.rmtree(target_dir)
    except Exception:
        pass
    return {"deleted": True}


@router.get("/posts/{post_id}/attachment")
def download_attachment(post_id: str, user: dict = Depends(get_current_user)):
    post = database.get_community_post(post_id)
    if post is None or not post.get("attachment_path"):
        raise HTTPException(status_code=404, detail="Attachment not found.")
    path = config.BASE_DIR / post["attachment_path"]
    if not path.exists():
        raise HTTPException(status_code=404, detail="Attachment not found.")
    return FileResponse(path, filename=post.get("attachment_name") or path.name)


@router.get("/comments/{comment_id}/attachment")
def download_comment_attachment(comment_id: str, user: dict = Depends(get_current_user)):
    comment = database.get_community_comment(comment_id)
    if comment is None or not comment.get("attachment_path"):
        raise HTTPException(status_code=404, detail="Attachment not found.")
    path = config.BASE_DIR / comment["attachment_path"]
    if not path.exists():
        raise HTTPException(status_code=404, detail="Attachment not found.")
    return FileResponse(path, filename=comment.get("attachment_name") or path.name)
