import enum
from datetime import UTC, datetime

from sqlalchemy import JSON, DateTime, Enum, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


def now() -> datetime:
    return datetime.now(UTC)


class ProjectKind(str, enum.Enum):
    existing = "existing"  # connect an existing repo
    new_app = "new_app"  # factory creates the repo from a template


class RequestStatus(str, enum.Enum):
    backlog = "backlog"  # saved, not yet triaged
    ready = "ready"  # approved, waiting to run
    in_progress = "in_progress"  # a run is going
    pr_open = "pr_open"  # PR waiting for human review
    done = "done"  # PR merged / closed by a person
    failed = "failed"  # last run failed or was cancelled


class Priority(str, enum.Enum):
    low = "low"
    medium = "medium"
    high = "high"
    urgent = "urgent"


class JobStatus(str, enum.Enum):
    """State of a project-level background job (brief analysis, suggestions)."""

    idle = "idle"
    running = "running"
    failed = "failed"


class RunStatus(str, enum.Enum):
    queued = "queued"
    running = "running"
    pr_open = "pr_open"
    merged = "merged"
    failed = "failed"
    cancelled = "cancelled"


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(320), unique=True)
    password_hash: Mapped[str] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class AuthSession(Base):
    """A logged-in browser."""

    __tablename__ = "auth_sessions"

    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class Project(Base):
    __tablename__ = "projects"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200), unique=True)
    kind: Mapped[ProjectKind] = mapped_column(Enum(ProjectKind))
    repo_url: Mapped[str | None] = mapped_column(String(500))
    # Optional local checkout: runs use git worktrees of it, so its remotes, git identity
    # and credentials are reused and the user's own working copy is never touched.
    local_path: Mapped[str | None] = mapped_column(String(1000))
    default_branch: Mapped[str] = mapped_column(String(100), default="main")
    template: Mapped[str | None] = mapped_column(String(100))
    install_command: Mapped[str | None] = mapped_column(String(500))
    test_command: Mapped[str | None] = mapped_column(String(500))
    lint_command: Mapped[str | None] = mapped_column(String(500))
    conventions: Mapped[str | None] = mapped_column(Text)
    max_attempts: Mapped[int | None] = mapped_column(Integer)
    max_cost_usd: Mapped[float | None] = mapped_column(Float)
    # Project brief: written by the analyst agent, reviewed/edited by a person, fed to every run.
    brief: Mapped[str | None] = mapped_column(Text)
    brief_status: Mapped[JobStatus] = mapped_column(Enum(JobStatus), default=JobStatus.idle)
    brief_error: Mapped[str | None] = mapped_column(Text)
    brief_reviewed: Mapped[bool] = mapped_column(default=False)
    brief_updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    suggest_status: Mapped[JobStatus] = mapped_column(Enum(JobStatus), default=JobStatus.idle)
    suggest_error: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)

    requests: Mapped[list["Request"]] = relationship(back_populates="project")


class Request(Base):
    __tablename__ = "requests"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id"))
    title: Mapped[str] = mapped_column(String(300))
    body: Mapped[str] = mapped_column(Text)
    source_url: Mapped[str | None] = mapped_column(String(500))  # e.g. GitHub issue
    status: Mapped[RequestStatus] = mapped_column(Enum(RequestStatus), default=RequestStatus.backlog)
    priority: Mapped[Priority] = mapped_column(Enum(Priority), default=Priority.medium)
    labels: Mapped[list[str]] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now, onupdate=now)

    project: Mapped[Project] = relationship(back_populates="requests")
    runs: Mapped[list["Run"]] = relationship(back_populates="request", order_by="Run.id")


class Run(Base):
    __tablename__ = "runs"

    id: Mapped[int] = mapped_column(primary_key=True)
    request_id: Mapped[int] = mapped_column(ForeignKey("requests.id"))
    status: Mapped[RunStatus] = mapped_column(Enum(RunStatus), default=RunStatus.queued)
    stage: Mapped[str | None] = mapped_column(String(50))
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    cost_usd: Mapped[float] = mapped_column(Float, default=0.0)
    branch: Mapped[str | None] = mapped_column(String(200))
    pr_url: Mapped[str | None] = mapped_column(String(500))
    error: Mapped[str | None] = mapped_column(Text)
    spec: Mapped[str | None] = mapped_column(Text)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)

    request: Mapped[Request] = relationship(back_populates="runs")
    events: Mapped[list["RunEvent"]] = relationship(back_populates="run")


class RunEvent(Base):
    __tablename__ = "run_events"

    id: Mapped[int] = mapped_column(primary_key=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("runs.id"), index=True)
    stage: Mapped[str] = mapped_column(String(50))
    type: Mapped[str] = mapped_column(String(50))  # log | tool | stage_start | stage_end | ...
    payload: Mapped[dict] = mapped_column(JSON, default=dict)
    ts: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)

    run: Mapped[Run] = relationship(back_populates="events")
