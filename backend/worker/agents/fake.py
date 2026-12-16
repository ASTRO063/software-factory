import asyncio
import json
from pathlib import Path

from app import events
from worker.agents.base import AgentResult

FAKE_BRIEF = """## Purpose
[fake] A demo project used to exercise the factory.

## Tech stack
[fake] Unknown.

## Structure
[fake] Single directory.

## How to install, run and test
[fake] Not confirmed.

## Conventions
[fake] None found.

## Risky areas
[fake] None found."""

FAKE_SUGGESTIONS = [
    {"title": "Add a health check endpoint", "body": "- Returns 200 with version", "priority": "high",
     "kind": "feature"},
    {"title": "Add input validation", "body": "- Reject empty names", "priority": "medium",
     "kind": "fix"},
]


class FakeStageAgent:
    """No-LLM stand-in (FACTORY_AGENTS_ENABLED=false) for UI development and tests."""

    def __init__(self, run_id: int | None):
        self.run_id = run_id

    async def run(self, *, stage: str, prompt: str, cwd: Path, **_) -> AgentResult:
        if self.run_id is not None:
            await events.emit(self.run_id, stage, "log", text=f"[fake] {stage} working in {cwd.name}")
        await asyncio.sleep(0.2)
        text = {
            "reviewer": "VERDICT: APPROVE",
            "planner": "# Spec\n- [fake] acceptance criteria\n\n# Tasks\n- [ ] implement",
            "analyst": FAKE_BRIEF,
            "suggest": "```json\n" + json.dumps(FAKE_SUGGESTIONS) + "\n```",
        }.get(stage, f"[fake] {stage} done")
        return AgentResult(text=text, cost_usd=0.01)
