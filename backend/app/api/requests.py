from fastapi import APIRouter, HTTPException

from app.db import Db
from app.models import Project, Request, Run
from app.schemas import RequestCreate, RunOut
from worker.runner import start_run

router = APIRouter(prefix="/requests", tags=["requests"])


@router.post("", response_model=RunOut, status_code=201)
async def create_request(body: RequestCreate, db: Db):
    """Create a request and immediately start a fully automatic run for it."""
    if not await db.get(Project, body.project_id):
        raise HTTPException(404, "Project not found")
    request = Request(**body.model_dump())
    db.add(request)
    await db.flush()
    run = Run(request_id=request.id)
    db.add(run)
    await db.commit()
    await db.refresh(run)
    start_run(run.id)
    return run
