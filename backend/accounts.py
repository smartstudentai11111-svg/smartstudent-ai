"""Roles, profiles, one-time email tokens and the admin panel's queries.

Who sees what
-------------
``owner``  the single account created from the environment on first start. It
           owns everything, can create admins, choose their permissions, ban or
           delete anyone, and read every search log.
``admin``  created only by the owner (or by an admin holding the ``admins``
           permission) with an explicit permission set. There is no sign-up path
           to an admin account: registration always produces a ``student``.
``student`` the normal workspace account.

A banned account cannot sign in, and every session it already had is deleted.
"""

from __future__ import annotations

import json
import re
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

from . import auth, config
from .database import _next_user_id, _now, _public_user, connect

ROLE_OWNER = "owner"
ROLE_ADMIN = "admin"
ROLE_STUDENT = "student"
PERMISSIONS = ("users", "admins")
USERNAME_RE = re.compile(r"^[A-Za-z0-9_.]{3,24}$")


def full_permissions() -> dict[str, bool]:
    return {name: True for name in PERMISSIONS}


def clean_permissions(raw: dict[str, Any] | None) -> dict[str, bool]:
    raw = raw or {}
    return {name: bool(raw.get(name)) for name in PERMISSIONS}


# -- accounts ------------------------------------------------------------
def ensure_owner(db_path: Path | None = None) -> dict[str, Any]:
    """Create the root account on first start, or repair its role."""
    with connect(db_path) as conn:
        row = conn.execute(
            "SELECT * FROM users WHERE role = ? ORDER BY created_at LIMIT 1", (ROLE_OWNER,)
        ).fetchone()
        if row:
            return _public_user(row)
        email = config.OWNER_EMAIL.strip().lower()
        existing = conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
        if existing:
            conn.execute(
                "UPDATE users SET role = ?, is_banned = 0, permissions = ? WHERE user_id = ?",
                (ROLE_OWNER, json.dumps(full_permissions()), existing["user_id"]),
            )
            row = conn.execute(
                "SELECT * FROM users WHERE user_id = ?", (existing["user_id"],)
            ).fetchone()
            return _public_user(row)
        user_id = _next_user_id(conn)
        conn.execute(
            """INSERT INTO users
               (user_id, name, email, password_hash, locale, created_at, role,
                permissions, email_verified, email_verified_at)
               VALUES (?,?,?,?,?,?,?,?,?,?)""",
            (
                user_id,
                config.OWNER_NAME,
                email,
                auth.hash_password(config.OWNER_PASSWORD),
                "ar",
                _now(),
                ROLE_OWNER,
                json.dumps(full_permissions()),
                1,
                _now(),
            ),
        )
        row = conn.execute("SELECT * FROM users WHERE user_id = ?", (user_id,)).fetchone()
    return _public_user(row)


def get(user_id: str, db_path: Path | None = None) -> dict[str, Any] | None:
    with connect(db_path) as conn:
        row = conn.execute("SELECT * FROM users WHERE user_id = ?", (user_id,)).fetchone()
    return _public_user(row) if row else None


def find_by_email(email: str, db_path: Path | None = None) -> dict[str, Any] | None:
    with connect(db_path) as conn:
        row = conn.execute(
            "SELECT * FROM users WHERE LOWER(email) = ?", ((email or "").strip().lower(),)
        ).fetchone()
    return _public_user(row) if row else None


def username_taken(username: str, except_user_id: str | None = None) -> bool:
    with connect() as conn:
        row = conn.execute(
            "SELECT user_id FROM users WHERE LOWER(username) = ?", (username.lower(),)
        ).fetchone()
    return bool(row) and row["user_id"] != except_user_id


def set_username(user_id: str, username: str | None) -> dict[str, Any]:
    username = (username or "").strip() or None
    if username is not None:
        if not USERNAME_RE.match(username):
            raise ValueError(
                "Username must be 3-24 characters: letters, numbers, dot or underscore."
            )
        if username_taken(username, user_id):
            raise ValueError("That username is already taken.")
    with connect() as conn:
        conn.execute("UPDATE users SET username = ? WHERE user_id = ?", (username, user_id))
    user = get(user_id)
    assert user is not None
    return user


def update_profile(user_id: str, changes: dict[str, Any]) -> dict[str, Any]:
    fields = {}
    if "name" in changes and changes["name"]:
        fields["name"] = " ".join(str(changes["name"]).split())
    if "bio" in changes and changes["bio"] is not None:
        fields["bio"] = str(changes["bio"]).strip()[:500]
    if "locale" in changes and changes["locale"] in config.LOCALES:
        fields["locale"] = changes["locale"]
    if fields:
        assignments = ", ".join(f"{key} = ?" for key in fields)
        with connect() as conn:
            conn.execute(
                f"UPDATE users SET {assignments} WHERE user_id = ?",
                [*fields.values(), user_id],
            )
    if "username" in changes:
        # A username is chosen once. Only the account holder's first choice is
        # accepted here; later changes go through an administrator.
        wanted = str(changes["username"] or "").strip()
        current = get(user_id)
        assert current is not None
        existing = (current.get("username") or "").strip()
        if existing and wanted and wanted != existing:
            raise ValueError(
                "Your username is permanent. Ask a site administrator to change it."
            )
        if wanted and wanted != existing:
            return set_username(user_id, wanted)
    user = get(user_id)
    assert user is not None
    return user


def set_avatar(user_id: str, path: str | None) -> None:
    with connect() as conn:
        conn.execute("UPDATE users SET avatar_path = ? WHERE user_id = ?", (path, user_id))


def set_password(user_id: str, password: str, verified: bool | None = None) -> None:
    with connect() as conn:
        conn.execute(
            "UPDATE users SET password_hash = ? WHERE user_id = ?",
            (auth.hash_password(password), user_id),
        )
        if verified:
            conn.execute(
                "UPDATE users SET email_verified = 1, email_verified_at = ? WHERE user_id = ?",
                (_now(), user_id),
            )


def mark_email_verified(user_id: str) -> None:
    with connect() as conn:
        conn.execute(
            "UPDATE users SET email_verified = 1, email_verified_at = COALESCE(email_verified_at, ?) WHERE user_id = ?",
            (_now(), user_id),
        )


def set_banned(user_id: str, banned: bool, reason: str | None = None) -> None:
    with connect() as conn:
        conn.execute(
            "UPDATE users SET is_banned = ?, ban_reason = ? WHERE user_id = ?",
            (1 if banned else 0, (reason or None) if banned else None, user_id),
        )
        if banned:
            conn.execute("DELETE FROM sessions WHERE user_id = ?", (user_id,))


def set_role(user_id: str, role: str) -> None:
    if role not in (ROLE_STUDENT, ROLE_ADMIN, ROLE_OWNER):
        raise ValueError("Unknown role.")
    with connect() as conn:
        conn.execute("UPDATE users SET role = ? WHERE user_id = ?", (role, user_id))


def set_permissions(user_id: str, permissions: dict[str, Any]) -> dict[str, bool]:
    cleaned = clean_permissions(permissions)
    with connect() as conn:
        conn.execute(
            "UPDATE users SET permissions = ? WHERE user_id = ?",
            (json.dumps(cleaned), user_id),
        )
    return cleaned


def delete_user(user_id: str) -> None:
    with connect() as conn:
        for table in ("documents", "tasks", "search_log", "sessions", "email_tokens"):
            conn.execute(f"DELETE FROM {table} WHERE user_id = ?", (user_id,))
        conn.execute("DELETE FROM users WHERE user_id = ?", (user_id,))


def invalidate_sessions(user_id: str) -> None:
    with connect() as conn:
        conn.execute("DELETE FROM sessions WHERE user_id = ?", (user_id,))


# -- one-time email tokens -----------------------------------------------
def issue_token(user_id: str, purpose: str, minutes: int) -> str:
    token = auth.new_session_token()
    digest = auth.token_digest(token)
    expires = (datetime.now() + timedelta(minutes=minutes)).isoformat(timespec="seconds")
    with connect() as conn:
        conn.execute(
            "UPDATE email_tokens SET used_at = ? WHERE user_id = ? AND purpose = ? AND used_at IS NULL",
            (_now(), user_id, purpose),
        )
        conn.execute(
            """INSERT INTO email_tokens (token_hash, user_id, purpose, created_at, expires_at)
               VALUES (?,?,?,?,?)""",
            (digest, user_id, purpose, _now(), expires),
        )
    return token


def consume_token(token: str, purpose: str) -> str | None:
    """Return the user id for a valid unused token, and burn it."""
    if not token:
        return None
    digest = auth.token_digest(token)
    with connect() as conn:
        row = conn.execute(
            "SELECT * FROM email_tokens WHERE token_hash = ? AND purpose = ?",
            (digest, purpose),
        ).fetchone()
        if row is None or row["used_at"] or row["expires_at"] < _now():
            return None
        conn.execute("UPDATE email_tokens SET used_at = ? WHERE token_hash = ?", (_now(), digest))
        return row["user_id"]


# -- admin queries -------------------------------------------------------
def _with_counts(row: Any) -> dict[str, Any]:
    user = _public_user(row)
    user["permissions"] = clean_permissions(user.get("permissions"))
    return user


def list_users(query: str | None = None, limit: int = 200) -> list[dict[str, Any]]:
    clauses, params = [], []
    if query:
        pattern = f"%{query.strip().lower()}%"
        clauses.append("(LOWER(u.email) LIKE ? OR LOWER(u.name) LIKE ? OR LOWER(COALESCE(u.username,'')) LIKE ?)")
        params.extend([pattern, pattern, pattern])
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    params.append(limit)
    with connect() as conn:
        rows = conn.execute(
            f"""SELECT u.*,
                  (SELECT COUNT(*) FROM documents d WHERE d.user_id = u.user_id) AS documents,
                  (SELECT COUNT(*) FROM tasks t WHERE t.user_id = u.user_id) AS tasks,
                  (SELECT COUNT(*) FROM sessions se WHERE se.user_id = u.user_id) AS sessions
                FROM users u {where}
                ORDER BY u.created_at DESC, u.user_id DESC LIMIT ?""",
            params,
        ).fetchall()
    return [_with_counts(row) for row in rows]


def user_detail(user_id: str) -> dict[str, Any] | None:
    users = {user["user_id"]: user for user in list_users(limit=1000)}
    return users.get(user_id)


def overview() -> dict[str, Any]:
    today = date.today().isoformat()
    with connect() as conn:
        def one(sql: str, params: tuple = ()) -> int:
            return int(conn.execute(sql, params).fetchone()[0])

        return {
            "users": one("SELECT COUNT(*) FROM users"),
            "students": one("SELECT COUNT(*) FROM users WHERE role = 'student'"),
            "admins": one("SELECT COUNT(*) FROM users WHERE role IN ('admin','owner')"),
            "banned": one("SELECT COUNT(*) FROM users WHERE is_banned = 1"),
            "documents": one("SELECT COUNT(*) FROM documents"),
            "tasks": one("SELECT COUNT(*) FROM tasks"),
            "searches_total": one("SELECT COUNT(*) FROM search_log"),
            "searches_today": one("SELECT COUNT(*) FROM search_log WHERE created_at LIKE ?", (f"{today}%",)),
            "new_users_today": one("SELECT COUNT(*) FROM users WHERE created_at LIKE ?", (f"{today}%",)),
            "sessions": one("SELECT COUNT(*) FROM sessions"),
            "today": today,
        }

def recent_users(limit: int = 5) -> list[dict[str, Any]]:
    with connect() as conn:
        rows = conn.execute(
            """SELECT user_id, name, email, username, role, created_at, email_verified
               FROM users ORDER BY created_at DESC LIMIT ?""",
            (limit,),
        ).fetchall()
    return [dict(row) for row in rows]

def log_action(
    actor_id: str | None, action: str, target: str | None = None, detail: str | None = None
) -> None:
    with connect() as conn:
        conn.execute(
            "INSERT INTO admin_actions (actor_id, action, target, detail, created_at) VALUES (?,?,?,?,?)",
            (actor_id, action, target, detail, _now()),
        )


def audit(limit: int = 100) -> list[dict[str, Any]]:
    with connect() as conn:
        rows = conn.execute(
            """SELECT a.*, u.email AS actor_email, u.name AS actor_name
               FROM admin_actions a LEFT JOIN users u ON u.user_id = a.actor_id
               ORDER BY a.id DESC LIMIT ?""",
            (limit,),
        ).fetchall()
    return [dict(row) for row in rows]
