import asyncio
import json
from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy import func, select
from sqlalchemy.orm import selectinload

from app import events
from app.db import Db
from app.models import Request, RequestStatus, Run, RunEvent, RunStatus
from app.schemas import DashboardOut, RunEventOut, RunWithRequest
from worker.runner import cancel_run

router = APIRouter(tags=["runs"])


@router.get("/runs", response_model=list[RunWithRequest])
async def list_runs(
    db: Db,
    project_id: int | None = None,
    status: RunStatus | None = None,
):
    q = select(Run).options(selectinload(Run.request)).order_by(Run.created_at.desc())
    if project_id is not None:
        q = q.join(Request).where(Request.project_id == project_id)
    if status is not None:
        q = q.where(Run.status == status)
    return (await db.scalars(q.limit(200))).all()


@router.get("/runs/{run_id}", response_model=RunWithRequest)
async def get_run(run_id: int, db: Db):
    run = await db.get(Run, run_id, options=[selectinload(Run.request)])
    if not run:
        raise HTTPException(404, "Run not found")
    return run


@router.get("/runs/{run_id}/events", response_model=list[RunEventOut])
async def run_events(run_id: int, db: Db):
    q = select(RunEvent).where(RunEvent.run_id == run_id).order_by(RunEvent.id)
    return (await db.scalars(q)).all()


@router.get("/runs/{run_id}/stream")
async def stream_run(run_id: int):
    """Server-sent events with live RunEvents for one run."""

    async def gen():
        q = events.subscribe(run_id)
        try:
            while True:
                try:
                    data = await asyncio.wait_for(q.get(), timeout=15)
                    yield f"data: {json.dumps(data)}\n\n"
                except TimeoutError:
                    yield ": keepalive\n\n"
        finally:
            events.unsubscribe(run_id, q)

    return StreamingResponse(gen(), media_type="text/event-stream")


@router.post("/runs/{run_id}/cancel", status_code=202)
async def cancel(run_id: int, db: Db):
    run = await db.get(Run, run_id)
    if not run:
        raise HTTPException(404, "Run not found")
    if run.status not in (RunStatus.queued, RunStatus.running):
        raise HTTPException(409, f"Run is already {run.status.value}")
    cancel_run(run_id)
    return {"ok": True}


@router.get("/dashboard", response_model=DashboardOut)
async def dashboard(db: Db):
    since = datetime.now(UTC) - timedelta(days=7)
    count = lambda *w: select(func.count(Run.id)).where(*w)
    running = await db.scalar(count(Run.status == RunStatus.running)) or 0
    prs = await db.scalar(count(Run.status == RunStatus.pr_open)) or 0
    ok = await db.scalar(
        count(Run.created_at >= since, Run.status.in_([RunStatus.pr_open, RunStatus.merged]))
    ) or 0
    failed = await db.scalar(count(Run.created_at >= since, Run.status == RunStatus.failed)) or 0
    backlog = await db.scalar(
        select(func.count(Request.id)).where(
            Request.status.in_([RequestStatus.backlog, RequestStatus.ready])
        )
    ) or 0
    spend = await db.scalar(
        select(func.coalesce(func.sum(Run.cost_usd), 0.0)).where(Run.created_at >= since)
    )
    recent = (
        await db.scalars(
            select(Run).options(selectinload(Run.request)).order_by(Run.created_at.desc()).limit(10)
        )
    ).all()
    return DashboardOut(
        running=running,
        prs_awaiting_review=prs,
        backlog=backlog,
        success_rate_7d=(ok / (ok + failed)) if (ok + failed) else None,
        spend_7d_usd=float(spend or 0),
        recent_runs=recent,
    )
