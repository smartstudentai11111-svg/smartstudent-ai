"""Accounts: sign up/in/out, profile, verification, password reset, Google.

Session tokens are opaque and HttpOnly; the browser never reads them. Every
one-time link (verify, reset) stores only a SHA-256 digest, expires, and is
burned on first use.
"""

from __future__ import annotations

import logging
import secrets
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, Request, Response, UploadFile
from fastapi.responses import FileResponse

from .. import accounts, auth, config, database, mail
from ..deps import get_current_user
from ..models import (
    AccountUpdate,
    ForgotPasswordRequest,
    GoogleAuthRequest,
    LoginRequest,
    PasswordChange,
    RegisterRequest,
    ResetPasswordRequest,
    TokenRequest,
)

log = logging.getLogger(__name__)
router = APIRouter(prefix="/api/auth", tags=["auth"])


def _start_session(response: Response, user_id: str) -> None:
    token = auth.new_session_token()
    database.create_session(user_id, auth.token_digest(token))
    response.set_cookie(
        key=config.SESSION_COOKIE,
        value=token,
        max_age=config.SESSION_DAYS * 24 * 3600,
        httponly=True,
        samesite="lax",
        secure=config.SECURE_COOKIES,
        path="/",
    )


def _mail_link(link: str, delivery: dict) -> dict:
    """Report delivery, and hand back the link only for the local outbox."""
    return {
        "provider": delivery.get("provider"),
        "link": link if delivery.get("provider") == "outbox" else None,
    }


def _send_verification(user: dict) -> dict:
    token = accounts.issue_token(user["user_id"], "verify", config.VERIFY_TOKEN_MINUTES)
    link = f"{config.APP_URL}/#/verify?token={token}"
    try:
        delivery = mail.verification_email(user["email"], user["name"], link)
    except Exception as exc:  # noqa: BLE001 - surfaced to the client
        log.warning("Verification email failed for %s: %s", user["user_id"], exc)
        return {"provider": "error", "link": None, "error": str(exc)}
    return _mail_link(link, delivery)


@router.post("/register", status_code=201)
def register(payload: RegisterRequest, response: Response) -> dict:
    try:
        user = database.create_user(
            name=payload.name,
            email=payload.email,
            password=payload.password,
            locale=payload.locale,
        )
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    database.purge_expired_sessions()
    _start_session(response, user["user_id"])
    log.info("Registered account %s", user["user_id"])
    return {"user": user, "verification": _send_verification(user)}


@router.post("/login")
def login(payload: LoginRequest, response: Response) -> dict:
    user = database.authenticate(payload.email, payload.password)
    if user is None:
        raise HTTPException(status_code=401, detail="Email or password is incorrect.")
    if user.get("is_banned"):
        raise HTTPException(
            status_code=403,
            detail="This account is suspended." + (f" Reason: {user['ban_reason']}" if user.get("ban_reason") else ""),
        )
    database.purge_expired_sessions()
    _start_session(response, user["user_id"])
    return {"user": user}


@router.post("/logout")
def logout(request: Request, response: Response) -> dict:
    token = request.cookies.get(config.SESSION_COOKIE)
    if token:
        database.delete_session(auth.token_digest(token))
    response.delete_cookie(config.SESSION_COOKIE, path="/")
    return {"ok": True}


@router.get("/me")
def me(user: dict = Depends(get_current_user)) -> dict:
    return {"user": user}


@router.patch("/me")
def update_me(payload: AccountUpdate, user: dict = Depends(get_current_user)) -> dict:
    changes = payload.model_dump(exclude_unset=True)
    try:
        updated = accounts.update_profile(user["user_id"], changes)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return {"user": updated}


@router.post("/me/avatar")
async def upload_avatar(
    file: UploadFile = File(...), user: dict = Depends(get_current_user)
) -> dict:
    ext = config.AVATAR_TYPES.get((file.content_type or "").lower())
    if ext is None:
        raise HTTPException(status_code=415, detail="Use a PNG, JPEG, WebP or GIF image.")
    data = await file.read()
    if not data:
        raise HTTPException(status_code=422, detail="The image is empty.")
    if len(data) > config.MAX_AVATAR_BYTES:
        raise HTTPException(
            status_code=413,
            detail=f"Images must be smaller than {config.MAX_AVATAR_BYTES // (1024 * 1024)} MB.",
        )
    config.AVATAR_DIR.mkdir(parents=True, exist_ok=True)
    target = config.AVATAR_DIR / f"{user['user_id']}{ext}"
    for old in config.AVATAR_DIR.glob(f"{user['user_id']}.*"):
        if old != target:
            old.unlink(missing_ok=True)
    target.write_bytes(data)
    accounts.set_avatar(user["user_id"], f"{user['user_id']}{ext}")
    refreshed = accounts.get(user["user_id"])
    assert refreshed is not None
    return {"user": refreshed}


@router.delete("/me/avatar")
def delete_avatar(user: dict = Depends(get_current_user)) -> dict:
    for old in config.AVATAR_DIR.glob(f"{user['user_id']}.*"):
        old.unlink(missing_ok=True)
    accounts.set_avatar(user["user_id"], None)
    refreshed = accounts.get(user["user_id"])
    assert refreshed is not None
    return {"user": refreshed}


@router.get("/avatar/{user_id}")
def get_avatar(user_id: str, user: dict = Depends(get_current_user)):
    target = accounts.get(user_id) if user_id != user["user_id"] else user
    if not target or not target.get("avatar_path"):
        raise HTTPException(status_code=404, detail="No picture for this account.")
    path = Path(config.AVATAR_DIR) / target["avatar_path"]
    if not path.exists():
        raise HTTPException(status_code=404, detail="No picture for this account.")
    return FileResponse(path, headers={"Cache-Control": "private, max-age=60"})


@router.post("/change-password")
def change_password(payload: PasswordChange, user: dict = Depends(get_current_user)) -> dict:
    current = database.authenticate(user["email"], payload.current_password)
    if current is None:
        raise HTTPException(status_code=403, detail="Your current password is incorrect.")
    accounts.set_password(user["user_id"], payload.new_password)
    accounts.invalidate_sessions(user["user_id"])
    return {"ok": True}


# -- email verification ---------------------------------------------------
@router.post("/verify-email/request")
def request_verification(user: dict = Depends(get_current_user)) -> dict:
    if user.get("email_verified"):
        return {"already_verified": True, "verification": None}
    return {"already_verified": False, "verification": _send_verification(user)}


@router.post("/verify-email")
def verify_email(payload: TokenRequest) -> dict:
    user_id = accounts.consume_token(payload.token, "verify")
    if user_id is None:
        raise HTTPException(status_code=400, detail="This link is invalid or has expired.")
    accounts.mark_email_verified(user_id)
    return {"ok": True, "user": accounts.get(user_id)}


# -- password reset -------------------------------------------------------
@router.post("/forgot-password")
def forgot_password(payload: ForgotPasswordRequest) -> dict:
    """Always answers the same way, whether or not the address exists."""
    user = accounts.find_by_email(payload.email)
    result: dict = {"ok": True, "sent": True}
    if user and not user.get("is_banned"):
        token = accounts.issue_token(user["user_id"], "reset", config.RESET_TOKEN_MINUTES)
        link = f"{config.APP_URL}/#/reset?token={token}"
        try:
            delivery = mail.reset_email(user["email"], user["name"], link)
            result["delivery"] = _mail_link(link, delivery)
        except Exception as exc:  # noqa: BLE001
            log.warning("Reset email failed for %s: %s", user["user_id"], exc)
            result["delivery"] = {"provider": "error", "error": str(exc), "link": None}
    return result


@router.post("/reset-password")
def reset_password(payload: ResetPasswordRequest, response: Response) -> dict:
    user_id = accounts.consume_token(payload.token, "reset")
    if user_id is None:
        raise HTTPException(status_code=400, detail="This link is invalid or has expired.")
    accounts.set_password(user_id, payload.password, verified=True)
    accounts.invalidate_sessions(user_id)
    _start_session(response, user_id)
    user = accounts.get(user_id)
    return {"ok": True, "user": user}


# -- Google ---------------------------------------------------------------
def _google_identity(credential: str) -> dict:
    import httpx

    try:
        response = httpx.get(
            "https://oauth2.googleapis.com/tokeninfo",
            params={"id_token": credential},
            timeout=15,
        )
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=503, detail="Could not reach Google. Try again.") from exc
    if response.status_code != 200:
        raise HTTPException(status_code=401, detail="Google could not verify this sign-in.")
    data = response.json()
    if data.get("aud") != config.google_client_id():
        raise HTTPException(status_code=401, detail="This Google token belongs to another app.")
    if str(data.get("email_verified", "")).lower() not in ("true", "1"):
        raise HTTPException(status_code=403, detail="Your Google email address is not verified.")
    if not data.get("email"):
        raise HTTPException(status_code=401, detail="Google did not return an email address.")
    return data


@router.post("/google")
def google_sign_in(payload: GoogleAuthRequest, response: Response) -> dict:
    if not config.google_client_id():
        raise HTTPException(
            status_code=503,
            detail="Google sign-in is not configured. Add SMARTSTUDENT_GOOGLE_CLIENT_ID to .env.",
        )
    identity = _google_identity(payload.credential)
    email = identity["email"].strip().lower()
    user = accounts.find_by_email(email)
    if user is None:
        try:
            user = database.create_user(
                name=identity.get("name") or email.split("@")[0],
                email=email,
                password=secrets.token_urlsafe(24),
                locale="en",
                email_verified=True,
                google_sub=identity.get("sub"),
            )
        except ValueError as exc:  # created concurrently
            user = accounts.find_by_email(email)
            if user is None:
                raise HTTPException(status_code=409, detail=str(exc)) from exc
    elif user.get("is_banned"):
        raise HTTPException(status_code=403, detail="This account is suspended.")
    else:
        accounts.mark_email_verified(user["user_id"])
        user = accounts.get(user["user_id"]) or user
    _start_session(response, user["user_id"])
    return {"user": user}


@router.get("/config")
def auth_config() -> dict:
    return {
        "google_client_id": config.google_client_id() or None,
        "mail_provider": mail.provider(),
        "verification_required": False,
    }


@router.get("/demo")
def demo_account() -> dict:
    exists = database.count_users() > 0
    return {
        "available": exists,
        "email": config.DEMO_EMAIL,
        "password": config.DEMO_PASSWORD,
    }
