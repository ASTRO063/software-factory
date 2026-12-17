from datetime import UTC, datetime
from pathlib import Path

from fastapi import APIRouter, HTTPException
from sqlalchemy import select

from app.db import Db
from app.models import JobStatus, Project, ProjectKind
from app.schemas import ProjectCreate, ProjectOut, ProjectUpdate
from worker import workspace
from worker.project_jobs import generate_brief, suggest_features
from worker.runner import spawn

router = APIRouter(prefix="/projects", tags=["projects"])


@router.get("", response_model=list[ProjectOut])
async def list_projects(db: Db):
    return (await db.scalars(select(Project).order_by(Project.created_at.desc()))).all()


@router.post("", response_model=ProjectOut, status_code=201)
async def create_project(body: ProjectCreate, db: Db):
    if body.kind == ProjectKind.existing and not (body.repo_url or body.local_path):
        raise HTTPException(422, "repo_url or local_path is required for existing-repo projects")
    if body.local_path:
        body.local_path = await _check_local_repo(body.local_path)
    if body.kind == ProjectKind.new_app and not body.template:
        raise HTTPException(422, "template is required for new-app projects")
    project = Project(**body.model_dump())
    db.add(project)
    await db.commit()
    await db.refresh(project)
    if project.kind == ProjectKind.existing:
        # Learn the repo once up front; a person reviews the brief before it is trusted.
        project.brief_status = JobStatus.running
        await db.commit()
        spawn(generate_brief(project.id))
    return project


async def _check_local_repo(raw: str) -> str:
    """Resolve a local path and make sure it is the top of a git repository."""
    path = Path(raw).expanduser().resolve()
    res = await workspace.sh("git rev-parse --show-toplevel", cwd=path) if path.is_dir() else None
    if not res or not res.ok:
        raise HTTPException(422, f"{path} is not a git repository")
    return res.output.strip()


async def _get(db: Db, project_id: int) -> Project:
    project = await db.get(Project, project_id)
    if not project:
        raise HTTPException(404, "Project not found")
    return project


@router.get("/{project_id}", response_model=ProjectOut)
async def get_project(project_id: int, db: Db):
    return await _get(db, project_id)


@router.patch("/{project_id}", response_model=ProjectOut)
async def update_project(project_id: int, body: ProjectUpdate, db: Db):
    project = await _get(db, project_id)
    changes = body.model_dump(exclude_unset=True)
    if changes.get("local_path"):
        changes["local_path"] = await _check_local_repo(changes["local_path"])
    for k, v in changes.items():
        setattr(project, k, v)
    if "brief" in changes:
        project.brief_updated_at = datetime.now(UTC)
    await db.commit()
    await db.refresh(project)
    return project


@router.post("/{project_id}/brief", response_model=ProjectOut, status_code=202)
async def regenerate_brief(project_id: int, db: Db):
    """(Re)run the repo analyst to write the project brief."""
    project = await _get(db, project_id)
    if project.kind != ProjectKind.existing or not (project.repo_url or project.local_path):
        raise HTTPException(422, "Briefs are generated from an existing repo; write one by hand")
    if project.brief_status == JobStatus.running:
        raise HTTPException(409, "The analyst is already running")
    project.brief_status = JobStatus.running
    project.brief_error = None
    await db.commit()
    spawn(generate_brief(project_id))
    return project


@router.post("/{project_id}/suggest", response_model=ProjectOut, status_code=202)
async def suggest(project_id: int, db: Db, count: int = 5):
    """Ask an agent for improvement ideas; they land in the backlog labelled 'suggested'."""
    project = await _get(db, project_id)
    if not project.brief:
        raise HTTPException(409, "Generate or write the project brief first")
    if not (project.repo_url or project.local_path):
        raise HTTPException(422, "Suggestions need a repo to read")
    if project.suggest_status == JobStatus.running:
        raise HTTPException(409, "Suggestions are already being generated")
    project.suggest_status = JobStatus.running
    project.suggest_error = None
    await db.commit()
    spawn(suggest_features(project_id, max(1, min(count, 10))))
    return project
