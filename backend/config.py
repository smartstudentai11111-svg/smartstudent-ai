"""Central configuration. All values can be overridden with environment variables.

No secrets are required by this prototype; the optional generative model is a
local open-source checkpoint, so .env only carries tuning knobs (see .env.example).
"""

from __future__ import annotations

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
FRONTEND_DIR = BASE_DIR / "frontend"
REPORTS_DIR = BASE_DIR / "reports"
CACHE_DIR = DATA_DIR / "cache"

try:  # optional: keep tuning knobs out of the shell history
    from dotenv import load_dotenv

    load_dotenv(BASE_DIR / ".env")
except Exception:  # pragma: no cover - dotenv is optional
    pass


def _env_bool(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _env_float(name: str, default: float) -> float:
    try:
        return float(os.getenv(name, default))
    except (TypeError, ValueError):
        return default


DB_PATH = Path(os.getenv("SMARTSTUDENT_DB", DATA_DIR / "smartstudent.db"))
DOCUMENTS_SEED = DATA_DIR / "documents.json"
TASKS_SEED = DATA_DIR / "tasks.json"
EVAL_QUERIES = DATA_DIR / "eval_queries.json"

SEMANTIC_MODEL = os.getenv(
    "SMARTSTUDENT_SEMANTIC_MODEL", "sentence-transformers/all-MiniLM-L6-v2"
)
ENABLE_SEMANTIC = _env_bool("SMARTSTUDENT_ENABLE_SEMANTIC", True)

# Retrieval defaults (also exposed in the research panel)
HYBRID_ALPHA = min(max(_env_float("SMARTSTUDENT_HYBRID_ALPHA", 0.5), 0.0), 1.0)
BM25_K1 = _env_float("SMARTSTUDENT_BM25_K1", 1.5)
BM25_B = min(max(_env_float("SMARTSTUDENT_BM25_B", 0.75), 0.0), 1.0)

# Answer generation. "extractive" is always available and fully offline;
# "flan-t5" enables the optional local sequence-to-sequence model.
GENERATOR_MODE = os.getenv("SMARTSTUDENT_GENERATOR", "extractive").strip().lower()
ANSWER_MODEL = os.getenv("SMARTSTUDENT_ANSWER_MODEL", "google/flan-t5-base")

# ChatGPT-style assistant. Any OpenAI-compatible endpoint works; the default
# points at the Freebuff API. Without a key the assistant falls back to the
# offline extractive answerer, so the app still runs with no credentials.
LLM_API_KEY = (os.getenv("LLM_API_KEY") or os.getenv("OPENAI_API_KEY") or "").strip()
LLM_BASE_URL = os.getenv("LLM_BASE_URL", "https://freebuff.com/api/v1/paid").rstrip("/")
LLM_MODEL = os.getenv("LLM_MODEL", "gpt-4o-mini").strip()
LLM_TEMPERATURE = min(max(_env_float("LLM_TEMPERATURE", 0.3), 0.0), 2.0)
LLM_MAX_TOKENS = int(os.getenv("LLM_MAX_TOKENS", "1000"))
LLM_TIMEOUT_SECONDS = _env_float("LLM_TIMEOUT_SECONDS", 60)
LLM_HISTORY_MESSAGES = int(os.getenv("LLM_HISTORY_MESSAGES", "12"))

# Offline chat model. When no API key is configured the assistant answers with
# this model on the local CPU, so the conversation works with no account
# anywhere. "auto" enables it only when LLM_API_KEY is empty; "off" disables it.
LOCAL_CHAT = os.getenv("SMARTSTUDENT_LOCAL_CHAT", "auto").strip().lower()
LOCAL_CHAT_MODEL = os.getenv("SMARTSTUDENT_LOCAL_CHAT_MODEL", "Qwen/Qwen2.5-1.5B-Instruct")
LOCAL_CHAT_MAX_TOKENS = int(os.getenv("SMARTSTUDENT_LOCAL_CHAT_MAX_TOKENS", "160"))
LOCAL_CHAT_THREADS = int(os.getenv("SMARTSTUDENT_LOCAL_CHAT_THREADS", "0"))
LOCAL_CHAT_ENABLED = LOCAL_CHAT == "on" or (LOCAL_CHAT == "auto" and not LLM_API_KEY)

# Accounts and sessions. The app is single-origin and served over plain HTTP on
# localhost, so the cookie is SameSite=Lax and not marked Secure; set
# SMARTSTUDENT_SECURE_COOKIES=1 when serving it behind HTTPS.
SESSION_COOKIE = os.getenv("SMARTSTUDENT_SESSION_COOKIE", "smartstudent_session")
# The admin site keeps its own cookie, scoped to /api/admin, so an admin can be
# signed in there and as a normal student in the same browser.
ADMIN_COOKIE = os.getenv("SMARTSTUDENT_ADMIN_COOKIE", "smartstudent_admin")
SESSION_DAYS = int(os.getenv("SMARTSTUDENT_SESSION_DAYS", "30"))
SECURE_COOKIES = _env_bool("SMARTSTUDENT_SECURE_COOKIES", False)
LOCALES = ("en", "ar")

# Sample account that owns the bundled 50-document demo collection, so a fresh
# install has something to search before any material is added.
DEMO_EMAIL = os.getenv("SMARTSTUDENT_DEMO_EMAIL", "demo@smartstudent.app")
DEMO_PASSWORD = os.getenv("SMARTSTUDENT_DEMO_PASSWORD", "demo1234")
DEMO_NAME = os.getenv("SMARTSTUDENT_DEMO_NAME", "Demo Student")

# The root account: created on first start if no account has the owner role.
# It is the only account that can create admin accounts and set permissions.
OWNER_EMAIL = os.getenv("SMARTSTUDENT_OWNER_EMAIL", "owner@smartstudent.app")
OWNER_PASSWORD = os.getenv("SMARTSTUDENT_OWNER_PASSWORD", "owner1234")
OWNER_NAME = os.getenv("SMARTSTUDENT_OWNER_NAME", "Site Owner")

# Public origin used in emailed links (verification, password reset).
APP_URL = os.getenv("SMARTSTUDENT_APP_URL", "http://127.0.0.1:8000").rstrip("/")
VERIFY_TOKEN_MINUTES = int(os.getenv("SMARTSTUDENT_VERIFY_TOKEN_MINUTES", "1440"))
RESET_TOKEN_MINUTES = int(os.getenv("SMARTSTUDENT_RESET_TOKEN_MINUTES", "60"))

# Google sign-in (Google Identity Services -> ID token verified server side).
# Only a client id is needed; no secret is used or stored.
GOOGLE_CLIENT_ID = os.getenv("SMARTSTUDENT_GOOGLE_CLIENT_ID", "").strip()
GOOGLE_CLIENT_KEY = "SMARTSTUDENT_GOOGLE_CLIENT_ID"


def _dotenv_value(name: str) -> str:
    """Read one key straight from .env (so edits apply without a restart)."""
    path = BASE_DIR / ".env"
    if not path.exists():
        return ""
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, raw = line.split("=", 1)
        if key.strip() == name:
            return raw.strip().strip('"').strip("'")
    return ""


def google_client_id() -> str:
    """The current Google client id; adding it to .env takes effect at once."""
    return (os.getenv(GOOGLE_CLIENT_KEY) or "").strip() or _dotenv_value(GOOGLE_CLIENT_KEY)

# Email delivery. Resend, SMTP, or the local outbox when neither is set.
RESEND_API_KEY = (os.getenv("SMARTSTUDENT_RESEND_API_KEY") or os.getenv("RESEND_API_KEY") or "").strip()
MAIL_FROM = os.getenv("SMARTSTUDENT_MAIL_FROM", "").strip()
SMTP_HOST = os.getenv("SMARTSTUDENT_SMTP_HOST", "").strip()
SMTP_PORT = int(os.getenv("SMARTSTUDENT_SMTP_PORT", "587"))
SMTP_USER = os.getenv("SMARTSTUDENT_SMTP_USER", "").strip()
SMTP_PASSWORD = os.getenv("SMARTSTUDENT_SMTP_PASSWORD", "")
SMTP_STARTTLS = _env_bool("SMARTSTUDENT_SMTP_STARTTLS", True)

if not MAIL_FROM:
    # A Gmail/IMAP mailbox rejects a foreign From address, so default to the
    # mailbox that authenticates; Resend uses its onboarding sender.
    MAIL_FROM = (
        f"SmartStudent AI <{SMTP_USER}>" if SMTP_HOST and SMTP_USER else "SmartStudent AI <onboarding@resend.dev>"
    )

# Profile pictures.
AVATAR_DIR = DATA_DIR / "avatars"
MAX_AVATAR_BYTES = int(os.getenv("SMARTSTUDENT_MAX_AVATAR_BYTES", 2 * 1024 * 1024))
AVATAR_TYPES = {
    "image/png": ".png",
    "image/jpeg": ".jpg",
    "image/webp": ".webp",
    "image/gif": ".gif",
}

MAX_UPLOAD_BYTES = int(os.getenv("SMARTSTUDENT_MAX_UPLOAD_BYTES", 5 * 1024 * 1024))
ALLOWED_UPLOAD_SUFFIXES = {".txt", ".md", ".text", ".pdf"}

CATEGORIES = (
    "course_description",
    "lecture_notes",
    "assignment",
    "project",
    "exam_schedule",
    "announcement",
    "study_notes",
    "other",
)

TASK_PRIORITIES = ("low", "medium", "high")
TASK_CATEGORIES = ("assignment", "exam_prep", "study", "project", "admin", "personal")

# CORS for local development only; the production deployment serves the
# frontend from the same origin, which is why this list stays empty by default.
CORS_ORIGINS = [
    origin.strip()
    for origin in os.getenv("SMARTSTUDENT_CORS_ORIGINS", "").split(",")
    if origin.strip()
]
