"""Task and deadline management. Every write re-indexes tasks for retrieval."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query

from .. import database
from ..deps import get_current_user, get_engine, rebuild_index
from ..ir.engine import IREngine
from ..models import TaskCreate, TaskUpdate

router = APIRouter(prefix="/api/tasks", tags=["tasks"])


@router.get("")
def list_tasks(
    completed: bool | None = Query(default=None),
    course: str | None = Query(default=None),
    user: dict = Depends(get_current_user),
) -> dict:
    tasks = database.list_tasks(user["user_id"], completed=completed, course=course)
    return {"count": len(tasks), "tasks": tasks}


@router.post("", status_code=201)
def create_task(
    payload: TaskCreate,
    engine: IREngine = Depends(get_engine),
    user: dict = Depends(get_current_user),
) -> dict:
    task = database.create_task(user["user_id"], payload.model_dump())
    rebuild_index(engine)
    return task


@router.get("/{task_id}")
def get_task(task_id: str, user: dict = Depends(get_current_user)) -> dict:
    task = database.get_task(user["user_id"], task_id)
    if task is None:
        raise HTTPException(status_code=404, detail=f"Task {task_id} not found.")
    return task


@router.patch("/{task_id}")
def update_task(
    task_id: str,
    payload: TaskUpdate,
    engine: IREngine = Depends(get_engine),
    user: dict = Depends(get_current_user),
) -> dict:
    if database.get_task(user["user_id"], task_id) is None:
        raise HTTPException(status_code=404, detail=f"Task {task_id} not found.")
    changes = payload.model_dump(exclude_unset=True)
    task = database.update_task(user["user_id"], task_id, changes)
    if task is None:
        raise HTTPException(status_code=404, detail=f"Task {task_id} not found.")
    rebuild_index(engine)
    return task


@router.delete("/{task_id}")
def delete_task(
    task_id: str,
    engine: IREngine = Depends(get_engine),
    user: dict = Depends(get_current_user),
) -> dict:
    if not database.delete_task(user["user_id"], task_id):
        raise HTTPException(status_code=404, detail=f"Task {task_id} not found.")
    rebuild_index(engine)
    return {"deleted": True, "task_id": task_id}
