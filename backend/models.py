"""Request and response models.

Validation lives here so routers stay thin and every bad input produces a
structured 422 instead of a 500.
"""

from __future__ import annotations

import re
from datetime import date
from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator, model_validator

from . import config

Method = Literal["keyword", "bm25", "semantic", "hybrid"]
Priority = Literal["low", "medium", "high"]
Fusion = Literal["weighted", "rrf"]


def _clean_optional(value: str | None) -> str | None:
    if value is None:
        return None
    value = value.strip()
    return value or None


def _check_date(value: str | None) -> str | None:
    value = _clean_optional(value)
    if value is None:
        return None
    try:
        return date.fromisoformat(value).isoformat()
    except ValueError as exc:
        raise ValueError("Dates must use the ISO format YYYY-MM-DD") from exc


class DocumentCreate(BaseModel):
    title: str = Field(..., min_length=3, max_length=200)
    body: str = Field(..., min_length=20, max_length=20000)
    category: str = Field(default="other", max_length=40)
    course: Optional[str] = Field(default=None, max_length=20)
    author: Optional[str] = Field(default=None, max_length=120)
    created_at: Optional[str] = None
    due_date: Optional[str] = None
    tags: list[str] = Field(default_factory=list, max_length=12)

    @field_validator("title", "body")
    @classmethod
    def _strip_required(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("This field cannot be empty")
        return value

    @field_validator("category")
    @classmethod
    def _known_category(cls, value: str) -> str:
        value = value.strip().lower()
        if value not in config.CATEGORIES:
            raise ValueError(f"Unknown category. Allowed: {', '.join(config.CATEGORIES)}")
        return value

    @field_validator("course", "author")
    @classmethod
    def _optional_text(cls, value: str | None) -> str | None:
        return _clean_optional(value)

    @field_validator("created_at", "due_date")
    @classmethod
    def _dates(cls, value: str | None) -> str | None:
        return _check_date(value)

    @field_validator("tags")
    @classmethod
    def _tags(cls, value: list[str]) -> list[str]:
        cleaned = []
        for tag in value:
            tag = str(tag).strip().lower()
            if tag and len(tag) <= 30 and tag not in cleaned:
                cleaned.append(tag)
        return cleaned[:12]


class DocumentUpdate(BaseModel):
    title: Optional[str] = Field(default=None, min_length=3, max_length=200)
    body: Optional[str] = Field(default=None, min_length=20, max_length=20000)
    category: Optional[str] = None
    course: Optional[str] = Field(default=None, max_length=20)
    author: Optional[str] = Field(default=None, max_length=120)
    created_at: Optional[str] = None
    due_date: Optional[str] = None
    tags: Optional[list[str]] = None

    @field_validator("category")
    @classmethod
    def _known_category(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip().lower()
        if value not in config.CATEGORIES:
            raise ValueError(f"Unknown category. Allowed: {', '.join(config.CATEGORIES)}")
        return value

    @field_validator("created_at", "due_date")
    @classmethod
    def _dates(cls, value: str | None) -> str | None:
        return _check_date(value)

    @field_validator("title", "body")
    @classmethod
    def _strip(cls, value: str | None) -> str | None:
        return value.strip() if value is not None else None


class TaskCreate(BaseModel):
    title: str = Field(..., min_length=3, max_length=160)
    description: str = Field(default="", max_length=2000)
    course: Optional[str] = Field(default=None, max_length=20)
    category: Optional[str] = Field(default=None, max_length=40)
    priority: Priority = "medium"
    due_date: Optional[str] = None
    completed: bool = False

    @field_validator("title")
    @classmethod
    def _title(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Title cannot be empty")
        return value

    @field_validator("due_date")
    @classmethod
    def _dates(cls, value: str | None) -> str | None:
        return _check_date(value)


class TaskUpdate(BaseModel):
    title: Optional[str] = Field(default=None, min_length=3, max_length=160)
    description: Optional[str] = Field(default=None, max_length=2000)
    course: Optional[str] = Field(default=None, max_length=20)
    category: Optional[str] = Field(default=None, max_length=40)
    priority: Optional[Priority] = None
    due_date: Optional[str] = None
    completed: Optional[bool] = None

    @field_validator("due_date")
    @classmethod
    def _dates(cls, value: str | None) -> str | None:
        return _check_date(value)


class SearchFilters(BaseModel):
    category: Optional[str] = Field(default=None, max_length=40)
    course: Optional[str] = Field(default=None, max_length=20)
    due_before: Optional[str] = None
    include_tasks: bool = True

    @field_validator("due_before")
    @classmethod
    def _dates(cls, value: str | None) -> str | None:
        return _check_date(value)

    @field_validator("category")
    @classmethod
    def _category(cls, value: str | None) -> str | None:
        if value in (None, "", "all"):
            return None
        value = value.strip().lower()
        if value not in config.CATEGORIES:
            raise ValueError(f"Unknown category. Allowed: {', '.join(config.CATEGORIES)}")
        return value


class SearchRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=400)
    method: Method = "hybrid"
    top_k: int = Field(default=10, ge=1, le=50)
    alpha: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    fusion: Fusion = "weighted"
    filters: Optional[SearchFilters] = None

    @field_validator("query")
    @classmethod
    def _query(cls, value: str) -> str:
        value = " ".join(value.split())
        if not value:
            raise ValueError("Query cannot be empty")
        return value


class AssistantRequest(SearchRequest):
    top_k: int = Field(default=5, ge=1, le=10)


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"] = "user"
    content: str = Field(..., min_length=1, max_length=8000)

    @field_validator("content")
    @classmethod
    def _content(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Message cannot be empty")
        return value


EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[A-Za-z]{2,}$")


class RegisterRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=80)
    email: str = Field(..., min_length=5, max_length=200)
    password: str = Field(..., min_length=8, max_length=128)
    locale: Literal["en", "ar"] = "en"

    @field_validator("name")
    @classmethod
    def _name(cls, value: str) -> str:
        value = " ".join(value.split())
        if len(value) < 2:
            raise ValueError("Please enter your name")
        return value

    @field_validator("email")
    @classmethod
    def _email(cls, value: str) -> str:
        value = value.strip().lower()
        if not EMAIL_RE.match(value):
            raise ValueError("Enter a valid email address")
        return value

    @field_validator("password")
    @classmethod
    def _password(cls, value: str) -> str:
        if len(value) < 8:
            raise ValueError("Use at least 8 characters")
        return value


class LoginRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=200)
    password: str = Field(..., min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def _email(cls, value: str) -> str:
        return value.strip().lower()


class AccountUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=80)
    locale: Optional[Literal["en", "ar"]] = None
    bio: Optional[str] = Field(default=None, max_length=500)
    username: Optional[str] = Field(default=None, max_length=24)

    @field_validator("name")
    @classmethod
    def _name(cls, value: str | None) -> str | None:
        return " ".join(value.split()) if value else value

    @field_validator("username")
    @classmethod
    def _username(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        if value == "":
            return ""
        if not re.match(r"^[A-Za-z0-9_.]{3,24}$", value):
            raise ValueError(
                "Username must be 3-24 characters: letters, numbers, dot or underscore."
            )
        return value

    @field_validator("bio")
    @classmethod
    def _bio(cls, value: str | None) -> str | None:
        return value.strip() if value is not None else None


class PasswordChange(BaseModel):
    current_password: str = Field(..., min_length=1, max_length=128)
    new_password: str = Field(..., min_length=8, max_length=128)

    @field_validator("new_password")
    @classmethod
    def _strong(cls, value: str) -> str:
        if len(value) < 8:
            raise ValueError("Use at least 8 characters")
        return value


class ForgotPasswordRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=200)

    @field_validator("email")
    @classmethod
    def _email(cls, value: str) -> str:
        return value.strip().lower()


class ResetPasswordRequest(BaseModel):
    token: str = Field(..., min_length=10, max_length=200)
    password: str = Field(..., min_length=8, max_length=128)

    @field_validator("password")
    @classmethod
    def _password(cls, value: str) -> str:
        if len(value) < 8:
            raise ValueError("Use at least 8 characters")
        return value


class TokenRequest(BaseModel):
    token: str = Field(..., min_length=10, max_length=200)


class GoogleAuthRequest(BaseModel):
    credential: str = Field(..., min_length=20, max_length=6000)


class AdminCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=80)
    email: str = Field(..., min_length=5, max_length=200)
    password: str = Field(..., min_length=8, max_length=128)
    permissions: dict[str, bool] = Field(default_factory=dict)

    @field_validator("name")
    @classmethod
    def _name(cls, value: str) -> str:
        return " ".join(value.split())

    @field_validator("email")
    @classmethod
    def _email(cls, value: str) -> str:
        value = value.strip().lower()
        if not EMAIL_RE.match(value):
            raise ValueError("Enter a valid email address")
        return value


class AdminPermissions(BaseModel):
    permissions: dict[str, bool] = Field(default_factory=dict)


class BanRequest(BaseModel):
    reason: str = Field(default="", max_length=300)

    @field_validator("reason")
    @classmethod
    def _reason(cls, value: str) -> str:
        return value.strip()


class RoleUpdate(BaseModel):
    role: Literal["student", "admin"] = "student"


class UsernameUpdate(BaseModel):
    """An administrator setting (or clearing) someone's username."""

    username: str = Field(default="", max_length=24)

    @field_validator("username")
    @classmethod
    def _clean(cls, value: str) -> str:
        return value.strip()


class ChatRequest(BaseModel):
    messages: list[ChatMessage] = Field(..., min_length=1, max_length=60)
    use_documents: bool = True
    method: Method = "hybrid"
    top_k: int = Field(default=5, ge=1, le=10)

    @model_validator(mode="after")
    def _last_is_user(self) -> "ChatRequest":
        if self.messages[-1].role != "user":
            raise ValueError("The last message must come from the user")
        return self


class EvaluationRequest(BaseModel):
    methods: list[Method] = Field(default_factory=lambda: list(("keyword", "bm25", "semantic", "hybrid")))
    top_k: int = Field(default=5, ge=1, le=20)
    alpha: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    query_ids: Optional[list[str]] = None

    @model_validator(mode="after")
    def _dedupe_methods(self) -> "EvaluationRequest":
        seen: list[str] = []
        for method in self.methods:
            if method not in seen:
                seen.append(method)
        self.methods = seen  # type: ignore[assignment]
        if not self.methods:
            raise ValueError("At least one retrieval method is required")
        return self


class LocationLinkCreate(BaseModel):
    """A new study link; the token is generated server side."""

    label: str = Field(default="", max_length=60)
    variant: Literal["plain", "video"] = "plain"

    @field_validator("label")
    @classmethod
    def _label(cls, value: str) -> str:
        return " ".join(value.split())


class LocationEvent(BaseModel):
    token: str = Field(..., min_length=6, max_length=64)
    kind: Literal["view", "denied", "prompt"] = "view"


class LocationPing(BaseModel):
    """Coordinates the visitor explicitly allowed the browser to share."""

    token: str = Field(..., min_length=6, max_length=64)
    lat: float = Field(..., ge=-90, le=90)
    lon: float = Field(..., ge=-180, le=180)
    acc: Optional[float] = Field(default=None, ge=0, le=200000)
    ms: Optional[int] = Field(default=None, ge=0, le=600000)
