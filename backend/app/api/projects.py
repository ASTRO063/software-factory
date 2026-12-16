from fastapi import APIRouter, HTTPException
from sqlalchemy import select

from app.db import Db
from app.models import Project, ProjectKind
from app.schemas import ProjectCreate, ProjectOut

router = APIRouter(prefix="/projects", tags=["projects"])


@router.get("", response_model=list[ProjectOut])
async def list_projects(db: Db):
    return (await db.scalars(select(Project).order_by(Project.created_at.desc()))).all()


@router.post("", response_model=ProjectOut, status_code=201)
async def create_project(body: ProjectCreate, db: Db):
    if body.kind == ProjectKind.existing and not body.repo_url:
        raise HTTPException(422, "repo_url is required for existing-repo projects")
    if body.kind == ProjectKind.new_app and not body.template:
        raise HTTPException(422, "template is required for new-app projects")
    project = Project(**body.model_dump())
    db.add(project)
    await db.commit()
    await db.refresh(project)
    return project


@router.get("/{project_id}", response_model=ProjectOut)
async def get_project(project_id: int, db: Db):
    project = await db.get(Project, project_id)
    if not project:
        raise HTTPException(404, "Project not found")
    return project
