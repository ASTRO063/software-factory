"""Project-level agent jobs: the repo analyst (project brief) and feature suggestions."""

import json
import logging
import re
import shutil
from datetime import UTC, datetime

from sqlalchemy import select

from app.config import settings
from app.db import SessionLocal
from app.models import JobStatus, Priority, Project, Request, RequestStatus
from worker import prompts, workspace
from worker.agents.claude import ClaudeStageAgent
from worker.agents.fake import FakeStageAgent

log = logging.getLogger(__name__)

READ_TOOLS = ["Read", "Glob", "Grep"]
SUGGESTED_LABEL = "suggested"
# Per-job spend caps; these jobs only read code.
BRIEF_BUDGET_USD = 2.0
SUGGEST_BUDGET_USD = 2.0


def _agent(trace: str):
    if settings.agents_enabled:
        return ClaudeStageAgent(None, settings.agent_model, trace=trace)
    return FakeStageAgent(None)


async def _set(project_id: int, **fields) -> None:
    async with SessionLocal() as db:
        project = await db.get(Project, project_id)
        for k, v in fields.items():
            setattr(project, k, v)
        await db.commit()


async def generate_brief(project_id: int) -> None:
    async with SessionLocal() as db:
        project = await db.get(Project, project_id)
    path = None
    try:
        path = await workspace.checkout_default(project, f"project-{project_id}-analysis")
        res = await _agent(f"project-{project_id}-brief").run(
            stage="analyst",
            prompt=prompts.ANALYST,
            system_prompt=f"Project conventions:\n{project.conventions or '(none)'}",
            cwd=path,
            # Bash lets the analyst try install/test commands; nothing is pushed.
            tools=READ_TOOLS + ["Bash"],
            max_budget_usd=BRIEF_BUDGET_USD,
        )
        if res.is_error or not res.text.strip():
            raise RuntimeError(res.text or "The analyst returned no brief")
        await _set(
            project_id,
            brief=res.text.strip(),
            brief_status=JobStatus.idle,
            brief_error=None,
            brief_reviewed=False,  # a person must review the new brief
            brief_updated_at=datetime.now(UTC),
        )
    except Exception as e:
        log.exception("brief for project %s failed", project_id)
        await _set(project_id, brief_status=JobStatus.failed, brief_error=str(e)[-4000:])
    finally:
        if path:
            shutil.rmtree(path, ignore_errors=True)


async def suggest_features(project_id: int, count: int = 5) -> None:
    async with SessionLocal() as db:
        project = await db.get(Project, project_id)
        titles = (
            await db.scalars(select(Request.title).where(Request.project_id == project_id))
        ).all()
    existing = (
        "Already in the backlog (do not repeat these):\n" + "\n".join(f"- {t}" for t in titles)
        if titles
        else ""
    )
    path = None
    try:
        path = await workspace.checkout_default(project, f"project-{project_id}-suggest")
        res = await _agent(f"project-{project_id}-suggest").run(
            stage="suggest",
            prompt=prompts.SUGGEST.format(count=count, existing=existing),
            system_prompt=f"Project brief:\n{project.brief or '(none)'}",
            cwd=path,
            tools=READ_TOOLS,
            max_budget_usd=SUGGEST_BUDGET_USD,
        )
        items = parse_suggestions(res.text)
        async with SessionLocal() as db:
            for item in items:
                kind = item.get("kind")
                db.add(Request(
                    project_id=project_id,
                    title=str(item["title"])[:300],
                    body=str(item.get("body", "")),
                    status=RequestStatus.backlog,
                    priority=_priority(item.get("priority")),
                    labels=[SUGGESTED_LABEL] + ([kind] if kind else []),
                ))
            await db.commit()
        await _set(project_id, suggest_status=JobStatus.idle, suggest_error=None)
    except Exception as e:
        log.exception("suggestions for project %s failed", project_id)
        await _set(project_id, suggest_status=JobStatus.failed, suggest_error=str(e)[-4000:])
    finally:
        if path:
            shutil.rmtree(path, ignore_errors=True)


def parse_suggestions(text: str) -> list[dict]:
    """Pull the JSON array out of the agent's answer (tolerates a ```json fence or prose)."""
    fenced = re.search(r"```(?:json)?\s*(\[.*?\])\s*```", text, re.DOTALL)
    raw = fenced.group(1) if fenced else text[text.find("[") : text.rfind("]") + 1]
    items = json.loads(raw)
    if not isinstance(items, list):
        raise TypeError("Expected a JSON array of suggestions")
    return [i for i in items if isinstance(i, dict) and i.get("title")]


def _priority(value) -> Priority:
    try:
        return Priority(value)
    except ValueError:
        return Priority.medium
