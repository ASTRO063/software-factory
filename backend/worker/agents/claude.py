from pathlib import Path

from claude_agent_sdk import (
    AssistantMessage,
    ClaudeAgentOptions,
    ResultMessage,
    SystemMessage,
    TextBlock,
    ThinkingBlock,
    ToolResultBlock,
    ToolUseBlock,
    UserMessage,
    query,
)

from app import events
from worker.agents.base import AgentResult
from worker.tracing import Trace


class ClaudeStageAgent:
    """Runs a stage with the Claude Agent SDK (Claude Code harness) inside the run's workspace."""

    def __init__(self, run_id: int | None, model: str, trace: str | None = None):
        """run_id=None for project-level jobs (brief, suggestions) that have no run log.

        trace names the local trace file; runs default to run-<id>.
        """
        self.run_id = run_id
        self.model = model
        self.trace_name = trace or (f"run-{run_id}" if run_id is not None else "adhoc")

    async def _emit(self, stage: str, type: str, **payload) -> None:
        if self.run_id is not None:
            await events.emit(self.run_id, stage, type, **payload)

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
        trace = Trace(self.trace_name, stage)
        trace.write("agent_start", model=self.model, tools=tools, cwd=str(cwd),
                    max_budget_usd=max_budget_usd, system_prompt=system_prompt, prompt=prompt)
        result = AgentResult(text="")
        names: dict[str, str] = {}  # tool_use_id -> tool name, to label results
        async for msg in query(prompt=prompt, options=options):
            if isinstance(msg, SystemMessage) and msg.subtype == "init":
                trace.write("session", session_id=msg.data.get("session_id"),
                            available_tools=msg.data.get("tools"), mcp_servers=msg.data.get("mcp_servers"))
            elif isinstance(msg, AssistantMessage):
                sub = msg.parent_tool_use_id  # set when a subagent (Task tool) is speaking
                for block in msg.content:
                    if isinstance(block, TextBlock) and block.text.strip():
                        trace.write("text", text=block.text, parent_tool_use_id=sub)
                        await self._emit(stage, "log", text=block.text)
                    elif isinstance(block, ThinkingBlock) and block.thinking.strip():
                        trace.write("thinking", text=block.thinking, parent_tool_use_id=sub)
                    elif isinstance(block, ToolUseBlock):
                        names[block.id] = block.name
                        trace.write("tool_use", id=block.id, name=block.name, input=block.input,
                                    parent_tool_use_id=sub)
                        await self._emit(stage, "tool", id=block.id, name=block.name,
                                         input=_short(block.input))
                if msg.usage:
                    trace.write("usage", usage=msg.usage, model=msg.model)
            elif isinstance(msg, UserMessage) and isinstance(msg.content, list):
                for block in msg.content:
                    if isinstance(block, ToolResultBlock):
                        output = _text(block.content)
                        rec = trace.write("tool_result", tool_use_id=block.tool_use_id,
                                          name=names.get(block.tool_use_id), is_error=bool(block.is_error),
                                          output=output)
                        await self._emit(stage, "tool_result", id=block.tool_use_id,
                                         name=names.get(block.tool_use_id), is_error=bool(block.is_error),
                                         duration_ms=rec.get("duration_ms"), output=output[:600])
            elif isinstance(msg, ResultMessage):
                trace.write("agent_end", is_error=msg.is_error, subtype=msg.subtype,
                            cost_usd=msg.total_cost_usd or 0.0, duration_ms=msg.duration_ms,
                            duration_api_ms=msg.duration_api_ms, num_turns=msg.num_turns,
                            usage=msg.usage, model_usage=msg.model_usage,
                            permission_denials=msg.permission_denials, result=msg.result)
                await self._emit(stage, "agent_end", cost_usd=msg.total_cost_usd or 0.0,
                                 duration_ms=msg.duration_ms, num_turns=msg.num_turns, usage=msg.usage,
                                 permission_denials=msg.permission_denials)
                result = AgentResult(
                    text=msg.result or "",
                    cost_usd=msg.total_cost_usd or 0.0,
                    is_error=msg.is_error,
                )
        return result


def _text(content) -> str:
    if content is None:
        return ""
    if isinstance(content, str):
        return content
    parts = []
    for c in content:
        if isinstance(c, dict):
            parts.append(c.get("text") or f"[{c.get('type', 'block')}]")
        else:
            parts.append(str(c))
    return "\n".join(parts)


def _short(value: dict, limit: int = 300) -> dict:
    return {k: (v[:limit] + "…" if isinstance(v, str) and len(v) > limit else v) for k, v in value.items()}
