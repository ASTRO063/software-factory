from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models import JobStatus, Priority, ProjectKind, RequestStatus, RunStatus


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# --- Login ------------------------------------------------------------------


class LoginIn(BaseModel):
    email: str = Field(max_length=320)
    password: str = Field(max_length=1000)


class UserOut(ORM):
    id: int
    email: str


# --- Projects ---------------------------------------------------------------


class ProjectCreate(BaseModel):
    name: str
    kind: ProjectKind
    repo_url: str | None = None
    local_path: str | None = None
    default_branch: str = "main"
    template: str | None = None
    install_command: str | None = None
    test_command: str | None = None
    lint_command: str | None = None
    conventions: str | None = None
    max_attempts: int | None = None
    max_cost_usd: float | None = None


class ProjectUpdate(BaseModel):
    """Partial update; only fields that are sent are changed."""

    name: str | None = None
    local_path: str | None = None
    default_branch: str | None = None
    install_command: str | None = None
    test_command: str | None = None
    lint_command: str | None = None
    conventions: str | None = None
    max_attempts: int | None = None
    max_cost_usd: float | None = None
    brief: str | None = None
    brief_reviewed: bool | None = None


class ProjectOut(ORM, ProjectCreate):
    id: int
    brief: str | None
    brief_status: JobStatus
    brief_error: str | None
    brief_reviewed: bool
    brief_updated_at: datetime | None
    suggest_status: JobStatus
    suggest_error: str | None
    created_at: datetime


# --- Requests (the backlog) -------------------------------------------------


class RequestCreate(BaseModel):
    project_id: int
    title: str
    body: str
    source_url: str | None = None
    priority: Priority = Priority.medium
    labels: list[str] = []
    run: bool = False  # True = save and start a run now; False = save to the backlog


class RequestUpdate(BaseModel):
    title: str | None = None
    body: str | None = None
    source_url: str | None = None
    status: RequestStatus | None = None
    priority: Priority | None = None
    labels: list[str] | None = None


class RequestBase(ORM):
    id: int
    project_id: int
    title: str
    body: str
    source_url: str | None
    status: RequestStatus
    priority: Priority
    labels: list[str]
    created_at: datetime
    updated_at: datetime


class RunSummary(ORM):
    id: int
    status: RunStatus
    stage: str | None
    attempts: int
    cost_usd: float
    pr_url: str | None
    created_at: datetime


class RequestOut(RequestBase):
    runs: list[RunSummary]


# --- Runs -------------------------------------------------------------------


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
    request: RequestBase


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
    backlog: int
    success_rate_7d: float | None
    spend_7d_usd: float
    recent_runs: list[RunWithRequest]
