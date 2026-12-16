"""Starts and tracks pipeline runs as in-process asyncio tasks (local MVP).

When hosted, replace start_run with enqueueing onto a Redis-backed queue consumed by worker processes.
"""

import asyncio
import logging
from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app import events
from app.config import settings
from app.db import SessionLocal
from app.models import Request, RequestStatus, Run, RunStatus
from worker import workspace
from worker.agents.claude import ClaudeStageAgent
from worker.agents.fake import FakeStageAgent
from worker.graph import RunContext, build_graph

log = logging.getLogger(__name__)
_tasks: dict[int, asyncio.Task] = {}


# Strong refs to fire-and-forget background jobs (brief, suggestions) so they aren't GC'd.
_jobs: set[asyncio.Task] = set()


def spawn(coro) -> None:
    task = asyncio.create_task(coro)
    _jobs.add(task)
    task.add_done_callback(_jobs.discard)


async def launch_run(db: AsyncSession, request: Request) -> Run:
    """Create a run for a request, mark the request in progress, and start the pipeline."""
    run = Run(request_id=request.id)
    db.add(run)
    request.status = RequestStatus.in_progress
    await db.commit()
    await db.refresh(run)
    start_run(run.id)
    return run


def start_run(run_id: int) -> None:
    task = asyncio.create_task(_execute(run_id))
    _tasks[run_id] = task
    task.add_done_callback(lambda _: _tasks.pop(run_id, None))


def cancel_run(run_id: int) -> None:
    if task := _tasks.get(run_id):
        task.cancel()


async def _update(run_id: int, **fields) -> None:
    async with SessionLocal() as db:
        run = await db.get(Run, run_id)
        for k, v in fields.items():
            setattr(run, k, v)
        await db.commit()


async def _sync_request(run_id: int) -> None:
    """Move the backlog request along with its run's outcome."""
    async with SessionLocal() as db:
        run = await db.get(Run, run_id, options=[selectinload(Run.request)])
        run.request.status = (
            RequestStatus.pr_open if run.status == RunStatus.pr_open else RequestStatus.failed
        )
        await db.commit()


async def _execute(run_id: int) -> None:
    async with SessionLocal() as db:
        run = await db.get(
            Run, run_id, options=[selectinload(Run.request).selectinload(Request.project)]
        )
        request, project = run.request, run.request.project

    await _update(run_id, status=RunStatus.running, stage="setup", started_at=datetime.now(UTC))
    final: dict = {}
    try:
        await events.emit(run_id, "setup", "stage_start")
        path, branch = await workspace.prepare(project, run_id)
        await _update(run_id, branch=branch)
        await events.emit(run_id, "setup", "stage_end", workspace=str(path), branch=branch)

        agent = (
            ClaudeStageAgent(run_id, settings.agent_model)
            if settings.agents_enabled
            else FakeStageAgent(run_id)
        )
        graph = build_graph(RunContext(project=project, path=path, branch=branch, agent=agent))
        initial = {
            "run_id": run_id,
            "title": request.title,
            "request": request.body,
            "attempts": 0,
            "cost_usd": 0.0,
            "max_attempts": project.max_attempts or settings.default_max_attempts,
            "max_cost_usd": project.max_cost_usd or settings.default_max_cost_usd,
        }
        config = {"configurable": {"thread_id": f"run-{run_id}"}}
        timeout = settings.default_max_minutes * 60

        async def drive():
            # Stream node updates so the Run row reflects the current stage live.
            async for update in graph.astream(initial, config, stream_mode="updates"):
                for node, delta in update.items():
                    final.update(delta or {})
                    await _update(
                        run_id,
                        stage=node,
                        attempts=final.get("attempts", 0),
                        cost_usd=final.get("cost_usd", 0.0),
                        spec=final.get("spec"),
                    )

        await asyncio.wait_for(drive(), timeout=timeout)

        if final.get("pr_url"):
            await _update(run_id, status=RunStatus.pr_open, pr_url=final["pr_url"], stage="done")
        else:
            await _update(run_id, status=RunStatus.failed, error=final.get("failed_reason"))
    except asyncio.CancelledError:
        await _update(run_id, status=RunStatus.cancelled, error="Cancelled by user")
        raise
    except TimeoutError:
        await _update(run_id, status=RunStatus.failed,
                      error=f"Timed out after {settings.default_max_minutes} minutes")
    except Exception as e:
        log.exception("run %s crashed", run_id)
        await _update(run_id, status=RunStatus.failed, error=str(e)[-4000:])
    finally:
        await _update(run_id, ended_at=datetime.now(UTC))
        await _sync_request(run_id)
        await events.emit(run_id, "run", "run_end")
