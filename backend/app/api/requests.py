from fastapi import APIRouter, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.db import Db
from app.models import Project, Request, RequestStatus
from app.schemas import RequestCreate, RequestOut, RequestUpdate, RunOut
from worker.runner import launch_run

router = APIRouter(prefix="/requests", tags=["requests"])


async def _get(db: Db, request_id: int) -> Request:
    request = await db.get(
        Request, request_id, options=[selectinload(Request.runs)], populate_existing=True
    )
    if not request:
        raise HTTPException(404, "Request not found")
    return request


@router.get("", response_model=list[RequestOut])
async def list_requests(
    db: Db,
    project_id: int | None = None,
    status: RequestStatus | None = None,
    label: str | None = None,
):
    q = select(Request).options(selectinload(Request.runs)).order_by(Request.updated_at.desc())
    if project_id is not None:
        q = q.where(Request.project_id == project_id)
    if status is not None:
        q = q.where(Request.status == status)
    requests = (await db.scalars(q.limit(500))).all()
    if label:  # JSON column: filter in Python to stay database-agnostic
        requests = [r for r in requests if label in (r.labels or [])]
    return requests


@router.post("", response_model=RequestOut, status_code=201)
async def create_request(body: RequestCreate, db: Db):
    """Save a request to the backlog, or save and start a run when `run` is true."""
    if not await db.get(Project, body.project_id):
        raise HTTPException(404, "Project not found")
    request = Request(**body.model_dump(exclude={"run"}))
    db.add(request)
    await db.commit()
    if body.run:
        await launch_run(db, request)
    return await _get(db, request.id)


@router.get("/{request_id}", response_model=RequestOut)
async def get_request(request_id: int, db: Db):
    return await _get(db, request_id)


@router.patch("/{request_id}", response_model=RequestOut)
async def update_request(request_id: int, body: RequestUpdate, db: Db):
    request = await _get(db, request_id)
    changes = body.model_dump(exclude_unset=True)
    if changes.get("status") == RequestStatus.in_progress:
        raise HTTPException(422, "Use POST /requests/{id}/run to start work")
    for k, v in changes.items():
        setattr(request, k, v)
    await db.commit()
    return await _get(db, request_id)


@router.post("/{request_id}/run", response_model=RunOut, status_code=201)
async def run_request(request_id: int, db: Db):
    """Start (or re-run) the pipeline for a backlog request."""
    request = await _get(db, request_id)
    if request.status == RequestStatus.in_progress:
        raise HTTPException(409, "This request already has a run in progress")
    return await launch_run(db, request)


@router.delete("/{request_id}", status_code=204)
async def delete_request(request_id: int, db: Db):
    request = await _get(db, request_id)
    if request.runs:
        raise HTTPException(409, "Requests with runs are kept for history; mark them done instead")
    await db.delete(request)
    await db.commit()
