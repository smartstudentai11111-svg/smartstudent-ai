"""Academic document management: list, view, create, upload, edit, delete."""

from __future__ import annotations

import io
import logging
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, UploadFile
from pydantic import ValidationError

from .. import config, database
from ..deps import get_current_user, get_engine, rebuild_index
from ..ir.engine import IREngine
from ..models import DocumentCreate, DocumentUpdate

log = logging.getLogger(__name__)
router = APIRouter(prefix="/api/documents", tags=["documents"])


def _validation_error(exc: ValidationError) -> HTTPException:
    details = "; ".join(
        f"{'.'.join(str(part) for part in error['loc'])}: {error['msg']}" for error in exc.errors()
    )
    return HTTPException(status_code=422, detail=f"Invalid document data. {details}")


def _extract_text(filename: str, data: bytes) -> str:
    suffix = Path(filename).suffix.lower()
    if suffix == ".pdf":
        try:
            from pypdf import PdfReader

            reader = PdfReader(io.BytesIO(data))
            if reader.is_encrypted:
                raise ValueError("The PDF is password protected.")
            pages = [(page.extract_text() or "") for page in reader.pages]
        except HTTPException:
            raise
        except Exception as exc:  # noqa: BLE001
            raise HTTPException(status_code=422, detail=f"Could not read the PDF: {exc}") from exc
        text = "\n".join(pages).strip()
        if not text:
            raise HTTPException(
                status_code=422,
                detail="No extractable text found in the PDF (it may be a scan).",
            )
        return text
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        return data.decode("latin-1", errors="replace")


@router.get("")
def list_documents(
    category: str | None = Query(default=None),
    course: str | None = Query(default=None),
    search: str | None = Query(default=None, max_length=200),
    limit: int = Query(default=200, ge=1, le=1000),
    user: dict = Depends(get_current_user),
) -> dict:
    documents = database.list_documents(
        user["user_id"], category=category, course=course, search=search, limit=limit
    )
    return {"count": len(documents), "documents": documents}


@router.post("", status_code=201)
def create_document(
    payload: DocumentCreate,
    engine: IREngine = Depends(get_engine),
    user: dict = Depends(get_current_user),
) -> dict:
    document = database.create_document(user["user_id"], payload.model_dump())
    rebuild_index(engine)
    return document


@router.post("/upload", status_code=201)
async def upload_document(
    file: UploadFile = File(...),
    title: str | None = Form(default=None),
    category: str = Form(default="other"),
    course: str | None = Form(default=None),
    author: str | None = Form(default=None),
    due_date: str | None = Form(default=None),
    tags: str | None = Form(default=None),
    engine: IREngine = Depends(get_engine),
    user: dict = Depends(get_current_user),
) -> dict:
    filename = file.filename or "upload.txt"
    suffix = Path(filename).suffix.lower()
    if suffix not in config.ALLOWED_UPLOAD_SUFFIXES:
        raise HTTPException(
            status_code=415,
            detail=(
                "Unsupported file type. Allowed: "
                + ", ".join(sorted(config.ALLOWED_UPLOAD_SUFFIXES))
            ),
        )
    data = await file.read(config.MAX_UPLOAD_BYTES + 1)
    if len(data) > config.MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=413,
            detail=f"File is larger than the {config.MAX_UPLOAD_BYTES // (1024 * 1024)} MB limit.",
        )
    if not data:
        raise HTTPException(status_code=422, detail="The uploaded file is empty.")

    text = _extract_text(filename, data)
    if len(text.strip()) < 20:
        raise HTTPException(
            status_code=422, detail="Extracted text is too short to be a useful document."
        )
    if len(text) > 20000:
        text = text[:20000]

    tag_list = [tag.strip() for tag in (tags or "").split(",") if tag.strip()]
    try:
        payload = DocumentCreate(
            title=(title or Path(filename).stem).strip(),
            body=text,
            category=category,
            course=course,
            author=author,
            due_date=due_date,
            tags=tag_list,
        )
    except ValidationError as exc:
        raise _validation_error(exc) from exc

    document = database.create_document(
        user["user_id"], {**payload.model_dump(), "source_filename": filename}
    )
    rebuild_index(engine)
    return document


@router.get("/{doc_id}")
def get_document(doc_id: str, user: dict = Depends(get_current_user)) -> dict:
    document = database.get_document(user["user_id"], doc_id)
    if document is None:
        raise HTTPException(status_code=404, detail=f"Document {doc_id} not found.")
    return document


@router.patch("/{doc_id}")
def update_document(
    doc_id: str,
    payload: DocumentUpdate,
    engine: IREngine = Depends(get_engine),
    user: dict = Depends(get_current_user),
) -> dict:
    if database.get_document(user["user_id"], doc_id) is None:
        raise HTTPException(status_code=404, detail=f"Document {doc_id} not found.")
    changes = payload.model_dump(exclude_unset=True)
    updated = database.update_document(user["user_id"], doc_id, changes)
    if updated is None:
        raise HTTPException(status_code=404, detail=f"Document {doc_id} not found.")
    rebuild_index(engine)
    return updated


@router.delete("/{doc_id}")
def delete_document(
    doc_id: str,
    engine: IREngine = Depends(get_engine),
    user: dict = Depends(get_current_user),
) -> dict:
    if not database.delete_document(user["user_id"], doc_id):
        raise HTTPException(status_code=404, detail=f"Document {doc_id} not found.")
    rebuild_index(engine)
    return {"deleted": True, "doc_id": doc_id}
