from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.models import ProjectKind, RunStatus


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class ProjectCreate(BaseModel):
    name: str
    kind: ProjectKind
    repo_url: str | None = None
    default_branch: str = "main"
    template: str | None = None
    install_command: str | None = None
    test_command: str | None = None
    lint_command: str | None = None
    conventions: str | None = None
    max_attempts: int | None = None
    max_cost_usd: float | None = None


class ProjectOut(ORM, ProjectCreate):
    id: int
    created_at: datetime


class RequestCreate(BaseModel):
    project_id: int
    title: str
    body: str
    source_url: str | None = None


class RequestOut(ORM):
    id: int
    project_id: int
    title: str
    body: str
    source_url: str | None
    created_at: datetime


class RunOut(ORM):
    id: int
    request_id: int
    status: RunStatus
    stage: str | None
    attempts: int
    cost_usd: float
    branch: str | None
    pr_url: str | None
    error: str | None
    spec: str | None
    started_at: datetime | None
    ended_at: datetime | None
    created_at: datetime


class RunWithRequest(RunOut):
    request: RequestOut


class RunEventOut(ORM):
    id: int
    run_id: int
    stage: str
    type: str
    payload: dict
    ts: datetime


class DashboardOut(BaseModel):
    running: int
    prs_awaiting_review: int
    success_rate_7d: float | None
    spend_7d_usd: float
    recent_runs: list[RunWithRequest]
