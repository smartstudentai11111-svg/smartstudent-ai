"""SQLite persistence layer.

Every function opens a short-lived connection (SQLite connections are not
thread-safe by default and FastAPI runs sync endpoints in a worker pool).

Tables
------
users      : accounts; every document, task and search row belongs to one
sessions   : opaque session tokens, stored as SHA-256 digests
documents  : academic documents, including user uploads
tasks      : student tasks; projected into the retrieval index as T-prefixed docs
search_log : queries served, used by the dashboard activity summary

Every read and write takes a ``user_id`` and filters on it, so one account can
never see another account's material. The retrieval index is shared in memory,
and the search call passes the same owner filter down to it.
"""

from __future__ import annotations

import json
import secrets
import sqlite3
from contextlib import contextmanager
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Iterator

from . import auth, config

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    user_id       TEXT PRIMARY KEY,
    name          TEXT NOT NULL,
    email         TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    locale        TEXT NOT NULL DEFAULT 'en',
    created_at    TEXT NOT NULL,
    username      TEXT,
    bio           TEXT NOT NULL DEFAULT '',
    avatar_path   TEXT,
    role          TEXT NOT NULL DEFAULT 'student',
    permissions   TEXT NOT NULL DEFAULT '{}',
    is_banned     INTEGER NOT NULL DEFAULT 0,
    ban_reason    TEXT,
    email_verified INTEGER NOT NULL DEFAULT 0,
    email_verified_at TEXT,
    google_sub    TEXT,
    created_by    TEXT
);

CREATE TABLE IF NOT EXISTS sessions (
    token_hash TEXT PRIMARY KEY,
    user_id    TEXT NOT NULL,
    created_at TEXT NOT NULL,
    expires_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_sessions_user ON sessions(user_id);

CREATE TABLE IF NOT EXISTS documents (
    doc_id          TEXT PRIMARY KEY,
    user_id         TEXT,
    title           TEXT NOT NULL,
    category        TEXT NOT NULL,
    course          TEXT,
    author          TEXT,
    created_at      TEXT,
    due_date        TEXT,
    tags            TEXT NOT NULL DEFAULT '[]',
    body            TEXT NOT NULL,
    source_filename TEXT,
    added_at        TEXT NOT NULL,
    updated_at      TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_documents_category ON documents(category);
CREATE INDEX IF NOT EXISTS idx_documents_course ON documents(course);


CREATE TABLE IF NOT EXISTS tasks (
    task_id     TEXT PRIMARY KEY,
    user_id     TEXT,
    title       TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    course      TEXT,
    category    TEXT,
    priority    TEXT NOT NULL DEFAULT 'medium',
    due_date    TEXT,
    completed   INTEGER NOT NULL DEFAULT 0,
    added_at    TEXT NOT NULL,
    updated_at  TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_tasks_due ON tasks(due_date);

CREATE TABLE IF NOT EXISTS search_log (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id    TEXT,
    query      TEXT NOT NULL,
    method     TEXT NOT NULL,
    top_k      INTEGER NOT NULL,
    latency_ms REAL NOT NULL,
    created_at TEXT NOT NULL
);

-- One-time links for email verification and password reset; only the digest of
-- the token is stored, exactly like session cookies.
CREATE TABLE IF NOT EXISTS email_tokens (
    token_hash TEXT PRIMARY KEY,
    user_id    TEXT NOT NULL,
    purpose    TEXT NOT NULL,
    created_at TEXT NOT NULL,
    expires_at TEXT NOT NULL,
    used_at    TEXT
);
CREATE INDEX IF NOT EXISTS idx_email_tokens_user ON email_tokens(user_id);

-- Every action an admin or the owner takes in the admin site.
CREATE TABLE IF NOT EXISTS admin_actions (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    actor_id   TEXT,
    action     TEXT NOT NULL,
    target     TEXT,
    detail     TEXT,
    created_at TEXT NOT NULL
);

-- Community forum: posts and comments (LinkedIn-like study discussion).
CREATE TABLE IF NOT EXISTS community_posts (
    post_id          TEXT PRIMARY KEY,
    user_id          TEXT NOT NULL,
    title            TEXT NOT NULL,
    body             TEXT NOT NULL,
    course           TEXT,
    attachment_path  TEXT,
    attachment_name  TEXT,
    created_at       TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_community_posts_course ON community_posts(course);
CREATE INDEX IF NOT EXISTS idx_community_posts_user ON community_posts(user_id);
CREATE INDEX IF NOT EXISTS idx_community_posts_created ON community_posts(created_at);

CREATE TABLE IF NOT EXISTS community_comments (
    comment_id       TEXT PRIMARY KEY,
    post_id          TEXT NOT NULL,
    user_id          TEXT NOT NULL,
    body             TEXT NOT NULL,
    attachment_path  TEXT,
    attachment_name  TEXT,
    created_at       TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_community_comments_post ON community_comments(post_id);

-- Consent-rate experiment: the share link is an ordinary site URL with
-- ``?study=<token>``, so only the token is stored, never a separate page.
CREATE TABLE IF NOT EXISTS location_links (
    link_id    TEXT PRIMARY KEY,
    user_id    TEXT NOT NULL,
    token      TEXT NOT NULL UNIQUE,
    label      TEXT NOT NULL DEFAULT '',
    variant    TEXT NOT NULL DEFAULT 'plain',
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_location_links_user ON location_links(user_id);

-- One row per page view and per refusal; a consent logs kind = 'shared' too.
CREATE TABLE IF NOT EXISTS location_events (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    link_id    TEXT NOT NULL,
    kind       TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_location_events_link ON location_events(link_id, id);

CREATE TABLE IF NOT EXISTS location_pings (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    link_id    TEXT NOT NULL,
    lat        REAL NOT NULL,
    lon        REAL NOT NULL,
    acc        REAL,
    ms         INTEGER,
    ua         TEXT,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_location_pings_link ON location_pings(link_id, id DESC);
"""

# Indexes on the ownership column are created after _migrate: a database from
# before accounts existed gains the column first, then the index.
INDEXES = """
CREATE INDEX IF NOT EXISTS idx_documents_user ON documents(user_id);
CREATE INDEX IF NOT EXISTS idx_tasks_user ON tasks(user_id);
CREATE INDEX IF NOT EXISTS idx_search_log_user ON search_log(user_id);
CREATE UNIQUE INDEX IF NOT EXISTS idx_users_username
    ON users(LOWER(username)) WHERE username IS NOT NULL;
"""


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


@contextmanager
def connect(db_path: Path | None = None) -> Iterator[sqlite3.Connection]:
    path = Path(db_path or config.DB_PATH)
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path, timeout=10)
    connection.row_factory = sqlite3.Row
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def _row_to_document(row: sqlite3.Row) -> dict[str, Any]:
    data = dict(row)
    try:
        data["tags"] = json.loads(data.get("tags") or "[]")
    except json.JSONDecodeError:
        data["tags"] = []
    return data


def _row_to_task(row: sqlite3.Row) -> dict[str, Any]:
    data = dict(row)
    data["completed"] = bool(data.get("completed"))
    return data


def _public_user(row: sqlite3.Row | dict[str, Any]) -> dict[str, Any]:
    data = dict(row)
    data.pop("password_hash", None)
    data.pop("session_expires", None)
    raw = data.get("permissions")
    if isinstance(raw, str):
        try:
            data["permissions"] = json.loads(raw or "{}")
        except json.JSONDecodeError:
            data["permissions"] = {}
    data["is_banned"] = bool(data.get("is_banned"))
    data["email_verified"] = bool(data.get("email_verified"))
    data.setdefault("role", "student")
    return data


# -- schema + seeding ----------------------------------------------------
USER_COLUMNS = {
    "username": "TEXT",
    "bio": "TEXT NOT NULL DEFAULT ''",
    "avatar_path": "TEXT",
    "role": "TEXT NOT NULL DEFAULT 'student'",
    "permissions": "TEXT NOT NULL DEFAULT '{}'",
    "is_banned": "INTEGER NOT NULL DEFAULT 0",
    "ban_reason": "TEXT",
    "email_verified": "INTEGER NOT NULL DEFAULT 0",
    "email_verified_at": "TEXT",
    "google_sub": "TEXT",
    "created_by": "TEXT",
}


def _migrate(conn: sqlite3.Connection) -> None:
    """Add the ownership columns to databases created before accounts existed."""
    for table in ("documents", "tasks", "search_log"):
        columns = {row["name"] for row in conn.execute(f"PRAGMA table_info({table})")}
        if "user_id" not in columns:
            conn.execute(f"ALTER TABLE {table} ADD COLUMN user_id TEXT")
    columns = {row["name"] for row in conn.execute("PRAGMA table_info(users)")}
    added = set()
    for name, definition in USER_COLUMNS.items():
        if name not in columns:
            conn.execute(f"ALTER TABLE users ADD COLUMN {name} {definition}")
            added.add(name)
    if "email_verified" in added:
        # Accounts that existed before verification was introduced count as
        # verified; only new sign-ups start unconfirmed.
        conn.execute(
            "UPDATE users SET email_verified = 1, email_verified_at = COALESCE(email_verified_at, created_at)"
        )

    # Community comments gained attachments after the first version.
    try:
        columns = {row["name"] for row in conn.execute("PRAGMA table_info(community_comments)")}
    except sqlite3.OperationalError:
        columns = set()
    for name, definition in {"attachment_path": "TEXT", "attachment_name": "TEXT"}.items():
        if columns and name not in columns:
            conn.execute(f"ALTER TABLE community_comments ADD COLUMN {name} {definition}")


def init_db(db_path: Path | None = None, seed: bool = True) -> dict[str, int]:
    path = Path(db_path or config.DB_PATH)
    if path.exists() and path.stat().st_size == 0:
        path.unlink()  # a zero-byte file from an interrupted run
    with connect(path) as conn:
        conn.executescript(SCHEMA)
        _migrate(conn)
        conn.executescript(INDEXES)

    demo = ensure_demo_user(path)
    from . import accounts  # imported here: accounts imports this module

    accounts.ensure_owner(path)
    with connect(path) as conn:
        # Sample rows from before accounts existed belong to the demo account.
        for table in ("documents", "tasks", "search_log"):
            conn.execute(
                f"UPDATE {table} SET user_id = ? WHERE user_id IS NULL", (demo["user_id"],)
            )

    counts = {"documents": 0, "tasks": 0, "users": 0}
    with connect(path) as conn:
        counts["documents"] = conn.execute("SELECT COUNT(*) FROM documents").fetchone()[0]
        counts["tasks"] = conn.execute("SELECT COUNT(*) FROM tasks").fetchone()[0]
        counts["users"] = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]

    if seed and counts["documents"] == 0:
        counts["documents"] = _seed_documents(path, demo["user_id"])
    if seed and counts["tasks"] == 0:
        counts["tasks"] = _seed_tasks(path, demo["user_id"])
    return counts


def _seed_documents(db_path: Path, user_id: str) -> int:
    if not config.DOCUMENTS_SEED.exists():
        return 0
    raw = json.loads(config.DOCUMENTS_SEED.read_text(encoding="utf-8"))
    now = _now()
    with connect(db_path) as conn:
        for doc in raw:
            conn.execute(
                """INSERT INTO documents
                   (doc_id, user_id, title, category, course, author, created_at, due_date,
                    tags, body, source_filename, added_at, updated_at)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (
                    doc["doc_id"],
                    user_id,
                    doc["title"],
                    doc["category"],
                    doc.get("course"),
                    doc.get("author"),
                    doc.get("created_at"),
                    doc.get("due_date"),
                    json.dumps(doc.get("tags", [])),
                    doc["body"],
                    None,
                    now,
                    now,
                ),
            )
    return len(raw)


def _seed_tasks(db_path: Path, user_id: str) -> int:
    if not config.TASKS_SEED.exists():
        return 0
    raw = json.loads(config.TASKS_SEED.read_text(encoding="utf-8"))
    now = _now()
    with connect(db_path) as conn:
        for task in raw:
            conn.execute(
                """INSERT INTO tasks
                   (task_id, user_id, title, description, course, category, priority,
                    due_date, completed, added_at, updated_at)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
                (
                    task["task_id"],
                    user_id,
                    task["title"],
                    task.get("description", ""),
                    task.get("course"),
                    task.get("category"),
                    task.get("priority", "medium"),
                    task.get("due_date"),
                    1 if task.get("completed") else 0,
                    now,
                    now,
                ),
            )
    return len(raw)


# -- accounts ------------------------------------------------------------
def _next_user_id(conn: sqlite3.Connection) -> str:
    rows = conn.execute("SELECT user_id FROM users WHERE user_id LIKE 'U%'").fetchall()
    highest = 0
    for row in rows:
        suffix = str(row[0])[1:]
        if suffix.isdigit():
            highest = max(highest, int(suffix))
    return f"U{highest + 1:03d}"


def ensure_demo_user(db_path: Path | None = None) -> dict[str, Any]:
    """Create the sample account that owns the bundled collection."""
    with connect(db_path) as conn:
        row = conn.execute(
            "SELECT * FROM users WHERE email = ?", (config.DEMO_EMAIL.lower(),)
        ).fetchone()
        if row:
            return _public_user(row)
        user_id = _next_user_id(conn)
        conn.execute(
            """INSERT INTO users (user_id, name, email, password_hash, locale, created_at)
               VALUES (?,?,?,?,?,?)""",
            (
                user_id,
                config.DEMO_NAME,
                config.DEMO_EMAIL.lower(),
                auth.hash_password(config.DEMO_PASSWORD),
                "en",
                _now(),
            ),
        )
        row = conn.execute("SELECT * FROM users WHERE user_id = ?", (user_id,)).fetchone()
    return _public_user(row)


def create_user(
    name: str,
    email: str,
    password: str,
    locale: str = "en",
    db_path: Path | None = None,
    role: str = "student",
    email_verified: bool = False,
    google_sub: str | None = None,
    created_by: str | None = None,
    permissions: dict[str, bool] | None = None,
) -> dict[str, Any]:
    email = email.strip().lower()
    with connect(db_path) as conn:
        existing = conn.execute("SELECT 1 FROM users WHERE email = ?", (email,)).fetchone()
        if existing:
            raise ValueError("An account with this email already exists.")
        user_id = _next_user_id(conn)
        conn.execute(
            """INSERT INTO users
               (user_id, name, email, password_hash, locale, created_at, role,
                email_verified, email_verified_at, google_sub, created_by, permissions)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                user_id,
                name.strip(),
                email,
                auth.hash_password(password),
                locale if locale in config.LOCALES else "en",
                _now(),
                role,
                1 if email_verified else 0,
                _now() if email_verified else None,
                google_sub,
                created_by,
                json.dumps(permissions or {}),
            ),
        )
        row = conn.execute("SELECT * FROM users WHERE user_id = ?", (user_id,)).fetchone()
    return _public_user(row)


def authenticate(email: str, password: str, db_path: Path | None = None) -> dict[str, Any] | None:
    with connect(db_path) as conn:
        row = conn.execute(
            "SELECT * FROM users WHERE email = ?", (email.strip().lower(),)
        ).fetchone()
    if row is None or not auth.verify_password(password, row["password_hash"]):
        return None
    return _public_user(row)


def get_user(user_id: str, db_path: Path | None = None) -> dict[str, Any] | None:
    with connect(db_path) as conn:
        row = conn.execute("SELECT * FROM users WHERE user_id = ?", (user_id,)).fetchone()
    return _public_user(row) if row else None


def update_user(user_id: str, changes: dict[str, Any], db_path: Path | None = None) -> dict[str, Any] | None:
    allowed = {"name", "locale"}
    fields = {key: value for key, value in changes.items() if key in allowed and value is not None}
    if "locale" in fields and fields["locale"] not in config.LOCALES:
        fields.pop("locale")
    if fields:
        assignments = ", ".join(f"{key} = ?" for key in fields)
        with connect(db_path) as conn:
            conn.execute(
                f"UPDATE users SET {assignments} WHERE user_id = ?",
                [*fields.values(), user_id],
            )
    return get_user(user_id, db_path)


def count_users(db_path: Path | None = None) -> int:
    with connect(db_path) as conn:
        return conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]


# -- sessions ------------------------------------------------------------
def create_session(user_id: str, token_hash: str, db_path: Path | None = None) -> str:
    expires_at = (datetime.now() + timedelta(days=config.SESSION_DAYS)).isoformat(timespec="seconds")
    with connect(db_path) as conn:
        conn.execute(
            "INSERT INTO sessions (token_hash, user_id, created_at, expires_at) VALUES (?,?,?,?)",
            (token_hash, user_id, _now(), expires_at),
        )
    return expires_at


def session_user(token_hash: str, db_path: Path | None = None) -> dict[str, Any] | None:
    with connect(db_path) as conn:
        row = conn.execute(
            """SELECT users.*, sessions.expires_at AS session_expires
               FROM sessions JOIN users ON users.user_id = sessions.user_id
               WHERE sessions.token_hash = ?""",
            (token_hash,),
        ).fetchone()
        if row is None:
            return None
        if row["session_expires"] < _now():
            conn.execute("DELETE FROM sessions WHERE token_hash = ?", (token_hash,))
            return None
    user = _public_user(row)
    user.pop("session_expires", None)
    return user


def delete_session(token_hash: str, db_path: Path | None = None) -> None:
    with connect(db_path) as conn:
        conn.execute("DELETE FROM sessions WHERE token_hash = ?", (token_hash,))


def purge_expired_sessions(db_path: Path | None = None) -> None:
    with connect(db_path) as conn:
        conn.execute("DELETE FROM sessions WHERE expires_at < ?", (_now(),))


# -- ids -----------------------------------------------------------------
def _next_id(prefix: str, table: str, column: str) -> str:
    with connect() as conn:
        rows = conn.execute(f"SELECT {column} FROM {table} WHERE {column} LIKE ?", (f"{prefix}%",)).fetchall()
    highest = 0
    for row in rows:
        suffix = str(row[0])[len(prefix) :]
        if suffix.isdigit():
            highest = max(highest, int(suffix))
    return f"{prefix}{highest + 1:03d}"


def next_document_id() -> str:
    return _next_id("D", "documents", "doc_id")


def next_task_id() -> str:
    return _next_id("T", "tasks", "task_id")


def next_community_post_id() -> str:
    return _next_id("P", "community_posts", "post_id")


def next_community_comment_id() -> str:
    return _next_id("C", "community_comments", "comment_id")


# -- documents -----------------------------------------------------------
def list_documents(
    user_id: str,
    category: str | None = None,
    course: str | None = None,
    search: str | None = None,
    limit: int = 200,
) -> list[dict[str, Any]]:
    clauses, params = ["user_id = ?"], [user_id]
    if category:
        clauses.append("category = ?")
        params.append(category)
    if course:
        clauses.append("UPPER(course) = ?")
        params.append(course.upper())
    if search:
        clauses.append("(LOWER(title) LIKE ? OR LOWER(body) LIKE ?)")
        pattern = f"%{search.lower()}%"
        params.extend([pattern, pattern])
    where = " AND ".join(clauses)
    params.append(limit)
    with connect() as conn:
        rows = conn.execute(
            f"SELECT * FROM documents WHERE {where} ORDER BY COALESCE(due_date, '9999'), doc_id LIMIT ?",
            params,
        ).fetchall()
    return [_row_to_document(row) for row in rows]


def list_all_documents(limit: int | None = None) -> list[dict[str, Any]]:
    """Every account's documents, for the shared retrieval index.

    Search results are filtered by owner in the engine, so the index may hold
    the whole corpus; no endpoint returns this list to a client.
    """
    query = "SELECT * FROM documents ORDER BY doc_id"
    params: list[Any] = []
    if limit is not None:
        query += " LIMIT ?"
        params.append(limit)
    with connect() as conn:
        rows = conn.execute(query, params).fetchall()
    return [_row_to_document(row) for row in rows]


def get_document(user_id: str, doc_id: str) -> dict[str, Any] | None:
    with connect() as conn:
        row = conn.execute(
            "SELECT * FROM documents WHERE doc_id = ? AND user_id = ?", (doc_id, user_id)
        ).fetchone()
    return _row_to_document(row) if row else None


def create_document(user_id: str, data: dict[str, Any], doc_id: str | None = None) -> dict[str, Any]:
    doc_id = doc_id or next_document_id()
    now = _now()
    with connect() as conn:
        conn.execute(
            """INSERT INTO documents
               (doc_id, user_id, title, category, course, author, created_at, due_date,
                tags, body, source_filename, added_at, updated_at)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                doc_id,
                user_id,
                data["title"],
                data["category"],
                data.get("course"),
                data.get("author"),
                data.get("created_at"),
                data.get("due_date"),
                json.dumps(data.get("tags") or []),
                data["body"],
                data.get("source_filename"),
                now,
                now,
            ),
        )
    created = get_document(user_id, doc_id)
    assert created is not None
    return created


def update_document(user_id: str, doc_id: str, changes: dict[str, Any]) -> dict[str, Any] | None:
    if not changes:
        return get_document(user_id, doc_id)
    allowed = {
        "title",
        "category",
        "course",
        "author",
        "created_at",
        "due_date",
        "body",
        "tags",
        "source_filename",
    }
    fields = {k: v for k, v in changes.items() if k in allowed and v is not None}
    if "tags" in fields:
        fields["tags"] = json.dumps(fields["tags"])
    if not fields:
        return get_document(user_id, doc_id)
    fields["updated_at"] = _now()
    assignments = ", ".join(f"{key} = ?" for key in fields)
    with connect() as conn:
        cursor = conn.execute(
            f"UPDATE documents SET {assignments} WHERE doc_id = ? AND user_id = ?",
            [*fields.values(), doc_id, user_id],
        )
        if cursor.rowcount == 0:
            return None
    return get_document(user_id, doc_id)


def delete_document(user_id: str, doc_id: str) -> bool:
    with connect() as conn:
        cursor = conn.execute(
            "DELETE FROM documents WHERE doc_id = ? AND user_id = ?", (doc_id, user_id)
        )
    return cursor.rowcount > 0


# -- tasks ---------------------------------------------------------------
def list_tasks(
    user_id: str, completed: bool | None = None, course: str | None = None
) -> list[dict[str, Any]]:
    clauses, params = ["user_id = ?"], [user_id]
    if completed is not None:
        clauses.append("completed = ?")
        params.append(1 if completed else 0)
    if course:
        clauses.append("UPPER(course) = ?")
        params.append(course.upper())
    where = " AND ".join(clauses)
    with connect() as conn:
        rows = conn.execute(
            f"SELECT * FROM tasks WHERE {where} ORDER BY completed ASC, COALESCE(due_date, '9999'), task_id",
            params,
        ).fetchall()
    return [_row_to_task(row) for row in rows]


def list_all_tasks() -> list[dict[str, Any]]:
    """Every account's tasks, for the shared retrieval index."""
    with connect() as conn:
        rows = conn.execute("SELECT * FROM tasks ORDER BY task_id").fetchall()
    return [_row_to_task(row) for row in rows]


def get_task(user_id: str, task_id: str) -> dict[str, Any] | None:
    with connect() as conn:
        row = conn.execute(
            "SELECT * FROM tasks WHERE task_id = ? AND user_id = ?", (task_id, user_id)
        ).fetchone()
    return _row_to_task(row) if row else None


def create_task(user_id: str, data: dict[str, Any], task_id: str | None = None) -> dict[str, Any]:
    task_id = task_id or next_task_id()
    now = _now()
    with connect() as conn:
        conn.execute(
            """INSERT INTO tasks
               (task_id, user_id, title, description, course, category, priority, due_date,
                completed, added_at, updated_at)
               VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
            (
                task_id,
                user_id,
                data["title"],
                data.get("description") or "",
                data.get("course"),
                data.get("category"),
                data.get("priority") or "medium",
                data.get("due_date"),
                1 if data.get("completed") else 0,
                now,
                now,
            ),
        )
    created = get_task(user_id, task_id)
    assert created is not None
    return created


def update_task(user_id: str, task_id: str, changes: dict[str, Any]) -> dict[str, Any] | None:
    allowed = {"title", "description", "course", "category", "priority", "due_date", "completed"}
    fields = {k: v for k, v in changes.items() if k in allowed and v is not None}
    if "completed" in fields:
        fields["completed"] = 1 if fields["completed"] else 0
    if not fields:
        return get_task(user_id, task_id)
    fields["updated_at"] = _now()
    assignments = ", ".join(f"{key} = ?" for key in fields)
    with connect() as conn:
        cursor = conn.execute(
            f"UPDATE tasks SET {assignments} WHERE task_id = ? AND user_id = ?",
            [*fields.values(), task_id, user_id],
        )
        if cursor.rowcount == 0:
            return None
    return get_task(user_id, task_id)


def delete_task(user_id: str, task_id: str) -> bool:
    with connect() as conn:
        cursor = conn.execute(
            "DELETE FROM tasks WHERE task_id = ? AND user_id = ?", (task_id, user_id)
        )
    return cursor.rowcount > 0


# -- search log ----------------------------------------------------------
def log_search(user_id: str, query: str, method: str, top_k: int, latency_ms: float) -> None:
    with connect() as conn:
        conn.execute(
            "INSERT INTO search_log (user_id, query, method, top_k, latency_ms, created_at) VALUES (?,?,?,?,?,?)",
            (user_id, query, method, top_k, latency_ms, _now()),
        )


def recent_searches(user_id: str, limit: int = 8) -> list[dict[str, Any]]:
    with connect() as conn:
        rows = conn.execute(
            "SELECT query, method, latency_ms, created_at FROM search_log WHERE user_id = ? ORDER BY id DESC LIMIT ?",
            (user_id, limit),
        ).fetchall()
    return [dict(row) for row in rows]


def search_stats(user_id: str) -> dict[str, Any]:
    with connect() as conn:
        row = conn.execute(
            "SELECT COUNT(*) AS total, COALESCE(AVG(latency_ms), 0) AS avg_latency FROM search_log WHERE user_id = ?",
            (user_id,),
        ).fetchone()
    return {"total_queries": row["total"], "avg_latency_ms": round(row["avg_latency"], 2)}


# -- dashboard -----------------------------------------------------------
def dashboard_data(user_id: str) -> dict[str, Any]:
    today = date.today().isoformat()
    tasks = list_tasks(user_id)
    documents = list_documents(user_id, limit=1000)

    def due(task: dict[str, Any]) -> str:
        return task.get("due_date") or "9999-12-31"

    open_tasks = [t for t in tasks if not t["completed"]]
    todays_tasks = [t for t in open_tasks if t.get("due_date") == today]
    overdue = [t for t in open_tasks if t.get("due_date") and t["due_date"] < today]
    upcoming_deadlines = sorted(
        [t for t in open_tasks if t.get("due_date") and t["due_date"] >= today], key=due
    )[:8]
    exams = sorted(
        [
            d
            for d in documents
            if d["category"] == "exam_schedule" and (d.get("due_date") or "") >= today
        ],
        key=lambda d: d.get("due_date") or "9999",
    )
    courses: dict[str, dict[str, Any]] = {}
    for doc in documents:
        course = doc.get("course")
        if not course:
            continue
        entry = courses.setdefault(
            course, {"course": course, "documents": 0, "open_tasks": 0, "next_due": None}
        )
        entry["documents"] += 1
    for task in open_tasks:
        course = task.get("course")
        if course and course in courses:
            courses[course]["open_tasks"] += 1
        elif course:
            courses[course] = {
                "course": course,
                "documents": 0,
                "open_tasks": 1,
                "next_due": task.get("due_date"),
            }
    for entry in courses.values():
        deadlines = [
            t.get("due_date")
            for t in open_tasks
            if t.get("course") == entry["course"] and t.get("due_date")
        ]
        entry["next_due"] = min(deadlines) if deadlines else None

    return {
        "today": today,
        "today_tasks": todays_tasks,
        "overdue_tasks": overdue,
        "upcoming_deadlines": upcoming_deadlines,
        "upcoming_exams": exams[:6],
        "courses": sorted(courses.values(), key=lambda c: c["course"]),
        "summary": {
            "documents": len(documents),
            "open_tasks": len(open_tasks),
            "completed_tasks": len(tasks) - len(open_tasks),
            "overdue_tasks": len(overdue),
            "exams_upcoming": len(exams),
            **search_stats(user_id),
        },
    }


# -- community forum -----------------------------------------------------
def list_community_posts(course: str | None = None, q: str | None = None, limit: int = 100) -> list[dict[str, Any]]:
    clauses, params = [], []
    if course:
        clauses.append("UPPER(course) = ?")
        params.append(course.upper())
    if q:
        clauses.append("(LOWER(title) LIKE ? OR LOWER(body) LIKE ?)")
        pattern = f"%{q.lower()}%"
        params.extend([pattern, pattern])
    where = ("WHERE " + " AND ".join(clauses)) if clauses else ""
    params.append(limit)
    with connect() as conn:
        rows = conn.execute(
            f"""SELECT p.*, u.name AS author_name, u.username AS author_username, u.avatar_path AS author_avatar,
                  (SELECT COUNT(*) FROM community_comments c WHERE c.post_id = p.post_id) AS comment_count
                FROM community_posts p LEFT JOIN users u ON u.user_id = p.user_id
                {where} ORDER BY p.created_at DESC, p.post_id DESC LIMIT ?""",
            params,
        ).fetchall()
    return [dict(row) for row in rows]


def get_community_post(post_id: str) -> dict[str, Any] | None:
    with connect() as conn:
        row = conn.execute(
            """SELECT p.*, u.name AS author_name, u.username AS author_username, u.avatar_path AS author_avatar
               FROM community_posts p LEFT JOIN users u ON u.user_id = p.user_id
               WHERE p.post_id = ?""",
            (post_id,),
        ).fetchone()
    return dict(row) if row else None


def create_community_post(user_id: str, data: dict[str, Any], post_id: str | None = None) -> dict[str, Any]:
    post_id = post_id or next_community_post_id()
    now = _now()
    with connect() as conn:
        conn.execute(
            """INSERT INTO community_posts
               (post_id, user_id, title, body, course, attachment_path, attachment_name, created_at)
               VALUES (?,?,?,?,?,?,?,?)""",
            (
                post_id,
                user_id,
                data["title"],
                data["body"],
                data.get("course"),
                data.get("attachment_path"),
                data.get("attachment_name"),
                now,
            ),
        )
    created = get_community_post(post_id)
    assert created is not None
    return created


def delete_community_post(user_id: str, post_id: str) -> bool:
    with connect() as conn:
        row = conn.execute(
            "SELECT user_id FROM community_posts WHERE post_id = ?", (post_id,)
        ).fetchone()
        if row is None or row["user_id"] != user_id:
            return False
        conn.execute("DELETE FROM community_comments WHERE post_id = ?", (post_id,))
        cursor = conn.execute(
            "DELETE FROM community_posts WHERE post_id = ? AND user_id = ?", (post_id, user_id)
        )
    return cursor.rowcount > 0


def list_community_comments(post_id: str) -> list[dict[str, Any]]:
    with connect() as conn:
        rows = conn.execute(
            """SELECT c.*, u.name AS author_name, u.username AS author_username, u.avatar_path AS author_avatar
               FROM community_comments c LEFT JOIN users u ON u.user_id = c.user_id
               WHERE c.post_id = ? ORDER BY c.created_at ASC, c.comment_id ASC""",
            (post_id,),
        ).fetchall()
    return [dict(row) for row in rows]


def get_community_comment(comment_id: str) -> dict[str, Any] | None:
    with connect() as conn:
        row = conn.execute(
            """SELECT c.*, u.name AS author_name, u.username AS author_username, u.avatar_path AS author_avatar
               FROM community_comments c LEFT JOIN users u ON u.user_id = c.user_id
               WHERE c.comment_id = ?""",
            (comment_id,),
        ).fetchone()
    return dict(row) if row else None


def create_community_comment(
    user_id: str,
    post_id: str,
    body: str,
    attachment_path: str | None = None,
    attachment_name: str | None = None,
    comment_id: str | None = None,
) -> dict[str, Any] | None:
    if get_community_post(post_id) is None:
        return None
    comment_id = comment_id or next_community_comment_id()
    now = _now()
    with connect() as conn:
        conn.execute(
            """INSERT INTO community_comments
               (comment_id, post_id, user_id, body, attachment_path, attachment_name, created_at)
               VALUES (?,?,?,?,?,?,?)""",
            (comment_id, post_id, user_id, body, attachment_path, attachment_name, now),
        )
    return get_community_comment(comment_id)


def delete_community_comment(user_id: str, comment_id: str) -> bool:
    with connect() as conn:
        row = conn.execute(
            "SELECT user_id FROM community_comments WHERE comment_id = ?", (comment_id,)
        ).fetchone()
        if row is None or row["user_id"] != user_id:
            return False
        cursor = conn.execute(
            "DELETE FROM community_comments WHERE comment_id = ? AND user_id = ?", (comment_id, user_id)
        )
    return cursor.rowcount > 0


def admin_delete_community_post(post_id: str) -> bool:
    """Delete a community post (and its comments) regardless of author."""
    with connect() as conn:
        conn.execute("DELETE FROM community_comments WHERE post_id = ?", (post_id,))
        cursor = conn.execute("DELETE FROM community_posts WHERE post_id = ?", (post_id,))
    return cursor.rowcount > 0


def admin_delete_community_comment(comment_id: str) -> bool:
    """Delete a community comment regardless of author."""
    with connect() as conn:
        cursor = conn.execute("DELETE FROM community_comments WHERE comment_id = ?", (comment_id,))
    return cursor.rowcount > 0


# -- location study links -------------------------------------------------
def next_location_link_id() -> str:
    return _next_id("L", "location_links", "link_id")


def create_location_link(
    user_id: str, label: str, variant: str = "plain", token: str | None = None
) -> dict[str, Any]:
    """Create a study link. The token is random: it is the only thing that
    proves a visitor came from a distributed link."""
    link_id = next_location_link_id()
    token = token or secrets.token_urlsafe(9)
    with connect() as conn:
        conn.execute(
            """INSERT INTO location_links (link_id, user_id, token, label, variant, created_at)
               VALUES (?,?,?,?,?,?)""",
            (link_id, user_id, token, label, variant, _now()),
        )
        row = conn.execute(
            "SELECT * FROM location_links WHERE link_id = ?", (link_id,)
        ).fetchone()
    return dict(row)


def get_location_link_by_token(token: str) -> dict[str, Any] | None:
    with connect() as conn:
        row = conn.execute(
            "SELECT * FROM location_links WHERE token = ?", (token,)
        ).fetchone()
    return dict(row) if row else None


def get_location_link(user_id: str, link_id: str) -> dict[str, Any] | None:
    with connect() as conn:
        row = conn.execute(
            "SELECT * FROM location_links WHERE link_id = ? AND user_id = ?",
            (link_id, user_id),
        ).fetchone()
    return dict(row) if row else None


def list_location_links(user_id: str) -> list[dict[str, Any]]:
    """The owner's links with their counters, newest first."""
    with connect() as conn:
        rows = conn.execute(
            """SELECT l.*,
                      (SELECT COUNT(*) FROM location_events e
                        WHERE e.link_id = l.link_id AND e.kind = 'view') AS views,
                      (SELECT COUNT(*) FROM location_events e
                        WHERE e.link_id = l.link_id AND e.kind = 'denied') AS denied,
                      (SELECT COUNT(*) FROM location_events e
                        WHERE e.link_id = l.link_id AND e.kind = 'shared') AS consents
               FROM location_links l
               WHERE l.user_id = ?
               ORDER BY l.created_at DESC, l.link_id DESC""",
            (user_id,),
        ).fetchall()
    return [dict(row) for row in rows]


def location_link_report(user_id: str, link_id: str) -> dict[str, Any] | None:
    """Counters plus the last 50 accepted positions for one of the owner's links."""
    with connect() as conn:
        row = conn.execute(
            "SELECT * FROM location_links WHERE link_id = ? AND user_id = ?",
            (link_id, user_id),
        ).fetchone()
        if row is None:
            return None
        pings = [
            dict(ping)
            for ping in conn.execute(
                """SELECT lat, lon, acc, ms, created_at FROM location_pings
                   WHERE link_id = ? ORDER BY id DESC LIMIT 50""",
                (link_id,),
            ).fetchall()
        ]
        rows = conn.execute(
            "SELECT kind, COUNT(*) FROM location_events WHERE link_id = ? GROUP BY kind",
            (link_id,),
        ).fetchall()
    counts = {str(kind): int(total) for kind, total in rows}
    views = counts.get("view", 0)
    consents = counts.get("shared", 0)
    times = sorted(ping["ms"] for ping in pings if ping.get("ms") is not None)
    return {
        "link": dict(row),
        "metrics": {
            "views": views,
            "denied": counts.get("denied", 0),
            "consents": consents,
            "consent_rate": round(consents / views, 4) if views else None,
            "median_ms": times[len(times) // 2] if times else None,
        },
        "pings": pings,
    }


def log_location_event(link_id: str, kind: str) -> None:
    with connect() as conn:
        conn.execute(
            "INSERT INTO location_events (link_id, kind, created_at) VALUES (?,?,?)",
            (link_id, kind, _now()),
        )


def create_location_ping(
    link_id: str,
    lat: float,
    lon: float,
    acc: float | None = None,
    ms: int | None = None,
    ua: str | None = None,
) -> None:
    with connect() as conn:
        conn.execute(
            """INSERT INTO location_pings (link_id, lat, lon, acc, ms, ua, created_at)
               VALUES (?,?,?,?,?,?,?)""",
            (link_id, lat, lon, acc, ms, ua, _now()),
        )


def delete_location_link(user_id: str, link_id: str) -> bool:
    """Delete a link with its events and positions (owner only)."""
    with connect() as conn:
        cursor = conn.execute(
            "DELETE FROM location_links WHERE link_id = ? AND user_id = ?", (link_id, user_id)
        )
        if cursor.rowcount:
            conn.execute("DELETE FROM location_events WHERE link_id = ?", (link_id,))
            conn.execute("DELETE FROM location_pings WHERE link_id = ?", (link_id,))
    return cursor.rowcount > 0
