import asyncio
from pathlib import Path

from app import events
from worker.agents.base import AgentResult


class FakeStageAgent:
    """No-LLM stand-in (FACTORY_AGENTS_ENABLED=false) for UI development and tests."""

    def __init__(self, run_id: int):
        self.run_id = run_id

    async def run(self, *, stage: str, prompt: str, cwd: Path, **_) -> AgentResult:
        await events.emit(self.run_id, stage, "log", text=f"[fake] {stage} working in {cwd.name}")
        await asyncio.sleep(0.2)
        text = "VERDICT: APPROVE" if stage == "reviewer" else f"[fake] {stage} done"
        if stage == "planner":
            text = "# Spec\n- [fake] acceptance criteria\n\n# Tasks\n- [ ] implement"
        return AgentResult(text=text, cost_usd=0.01)
