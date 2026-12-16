from pathlib import Path

from claude_agent_sdk import (
    AssistantMessage,
    ClaudeAgentOptions,
    ResultMessage,
    TextBlock,
    ToolUseBlock,
    query,
)

from app import events
from worker.agents.base import AgentResult


class ClaudeStageAgent:
    """Runs a stage with the Claude Agent SDK (Claude Code harness) inside the run's workspace."""

    def __init__(self, run_id: int | None, model: str):
        """run_id=None for project-level jobs (brief, suggestions) that have no run log."""
        self.run_id = run_id
        self.model = model

    async def run(
        self,
        *,
        stage: str,
        prompt: str,
        system_prompt: str,
        cwd: Path,
        tools: list[str],
        max_budget_usd: float,
    ) -> AgentResult:
        options = ClaudeAgentOptions(
            cwd=str(cwd),
            model=self.model,
            system_prompt=system_prompt,
            # Listed tools run without prompting; anything else is denied (fully automatic).
            allowed_tools=tools,
            max_budget_usd=max(max_budget_usd, 0.01),
            setting_sources=["project"],  # pick up the target repo's CLAUDE.md
        )
        result = AgentResult(text="")
        async for msg in query(prompt=prompt, options=options):
            if isinstance(msg, AssistantMessage):
                for block in msg.content:
                    if self.run_id is None:
                        continue
                    if isinstance(block, TextBlock) and block.text.strip():
                        await events.emit(self.run_id, stage, "log", text=block.text)
                    elif isinstance(block, ToolUseBlock):
                        await events.emit(
                            self.run_id, stage, "tool", name=block.name, input=_short(block.input)
                        )
            elif isinstance(msg, ResultMessage):
                result = AgentResult(
                    text=msg.result or "",
                    cost_usd=msg.total_cost_usd or 0.0,
                    is_error=msg.is_error,
                )
        return result


def _short(value: dict, limit: int = 300) -> dict:
    return {k: (v[:limit] + "…" if isinstance(v, str) and len(v) > limit else v) for k, v in value.items()}
