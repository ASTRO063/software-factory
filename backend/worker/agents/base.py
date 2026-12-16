from dataclasses import dataclass
from pathlib import Path
from typing import Protocol


@dataclass
class AgentResult:
    text: str
    cost_usd: float = 0.0
    is_error: bool = False


class StageAgent(Protocol):
    """One pipeline stage's worker. Swap implementations per stage without touching the graph."""

    async def run(
        self,
        *,
        stage: str,
        prompt: str,
        system_prompt: str,
        cwd: Path,
        tools: list[str],
        max_budget_usd: float,
    ) -> AgentResult: ...
