"""LangGraph pipeline: Planner -> Coder -> Tester -> Reviewer -> Publisher, with fix loops."""

from dataclasses import dataclass
from pathlib import Path

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph

from app import events
from app.config import settings
from app.models import Project
from worker import prompts, workspace
from worker.agents.base import StageAgent
from worker.state import RunState

READ_TOOLS = ["Read", "Glob", "Grep"]
WRITE_TOOLS = READ_TOOLS + ["Write", "Edit", "Bash"]


@dataclass
class RunContext:
    """Non-serializable things nodes need (kept out of the checkpointed state)."""

    project: Project
    path: Path
    branch: str
    agent: StageAgent


def build_graph(ctx: RunContext):
    system = prompts.BASE.format(
        conventions=ctx.project.conventions or "(none)",
        brief=ctx.project.brief or "(no brief yet)",
    )

    async def call(state: RunState, stage: str, prompt: str, tools: list[str]):
        await events.emit(state["run_id"], stage, "stage_start")
        res = await ctx.agent.run(
            stage=stage,
            prompt=prompt,
            system_prompt=system,
            cwd=ctx.path,
            tools=tools,
            max_budget_usd=state["max_cost_usd"] - state.get("cost_usd", 0.0),
        )
        cost = state.get("cost_usd", 0.0) + res.cost_usd
        await events.emit(state["run_id"], stage, "stage_end", cost_usd=cost, is_error=res.is_error)
        return res, cost

    async def planner(state: RunState) -> RunState:
        prompt = f"{prompts.PLANNER}\n\n# Request: {state['title']}\n\n{state['request']}"
        res, cost = await call(state, "planner", prompt, WRITE_TOOLS)
        return {"spec": res.text, "cost_usd": cost}

    async def coder(state: RunState) -> RunState:
        prompt = prompts.CODER
        if state.get("feedback"):
            prompt += f"\n\nThe previous attempt was rejected. Fix this:\n{state['feedback']}"
        attempts = state.get("attempts", 0) + 1
        await events.emit(state["run_id"], "coder", "attempt", attempt=attempts)
        _, cost = await call(state, "coder", prompt, WRITE_TOOLS)
        return {"attempts": attempts, "cost_usd": cost, "feedback": ""}

    async def tester(state: RunState) -> RunState:
        res, cost = await call(state, "tester", prompts.TESTER, WRITE_TOOLS)
        passed, output = not res.is_error, res.text
        # The project's own test command is the source of truth when configured.
        if ctx.project.test_command:
            cmd = await workspace.sh(ctx.project.test_command, cwd=ctx.path)
            passed, output = cmd.ok, cmd.output
            await events.emit(state["run_id"], "tester", "test_result", passed=passed, output=output[-4000:])
        return {
            "cost_usd": cost,
            "test_passed": passed,
            "test_output": output,
            "feedback": "" if passed else f"Tests failed:\n{output[-6000:]}",
        }

    async def reviewer(state: RunState) -> RunState:
        res, cost = await call(state, "reviewer", prompts.REVIEWER, READ_TOOLS + ["Bash"])
        approved = "VERDICT: APPROVE" in res.text
        return {
            "cost_usd": cost,
            "review_approved": approved,
            "review_notes": res.text,
            "feedback": "" if approved else f"Code review requested changes:\n{res.text}",
        }

    async def publisher(state: RunState) -> RunState:
        await events.emit(state["run_id"], "publisher", "stage_start")
        body = (
            f"{state['request']}\n\n## Spec\n{state.get('spec', '')}\n\n"
            f"## Review\n{state.get('review_notes', '')}\n\n"
            f"---\nOpened by Software Factory · run #{state['run_id']} · "
            f"{state.get('attempts', 0)} attempt(s) · ${state.get('cost_usd', 0):.2f}"
        )
        if settings.publish_enabled:
            pr_url = await workspace.publish(ctx.project, ctx.path, ctx.branch, state["title"], body)
        else:  # local dry run: commit on the branch, no push
            await workspace.sh(f"git add -A && git commit -qm {workspace._q(state['title'])}", ctx.path)
            pr_url = f"local://{ctx.path}#{ctx.branch}"
        await events.emit(state["run_id"], "publisher", "stage_end", pr_url=pr_url)
        return {"pr_url": pr_url}

    async def fail(state: RunState) -> RunState:
        reason = (
            "Budget exhausted"
            if state.get("cost_usd", 0) >= state["max_cost_usd"]
            else f"Gave up after {state.get('attempts', 0)} attempt(s)"
        )
        return {"failed_reason": f"{reason}. Last feedback:\n{state.get('feedback', '')[-2000:]}"}

    def can_retry(state: RunState) -> bool:
        return (
            state.get("attempts", 0) < state["max_attempts"]
            and state.get("cost_usd", 0) < state["max_cost_usd"]
        )

    def after_tester(state: RunState) -> str:
        if state["test_passed"]:
            return "reviewer"
        return "coder" if can_retry(state) else "fail"

    def after_reviewer(state: RunState) -> str:
        if state["review_approved"]:
            return "publisher"
        return "coder" if can_retry(state) else "fail"

    g = StateGraph(RunState)
    for name, fn in [("planner", planner), ("coder", coder), ("tester", tester),
                     ("reviewer", reviewer), ("publisher", publisher), ("fail", fail)]:
        g.add_node(name, fn)
    g.add_edge(START, "planner")
    g.add_edge("planner", "coder")
    g.add_edge("coder", "tester")
    g.add_conditional_edges("tester", after_tester, ["reviewer", "coder", "fail"])
    g.add_conditional_edges("reviewer", after_reviewer, ["publisher", "coder", "fail"])
    g.add_edge("publisher", END)
    g.add_edge("fail", END)
    # TODO: swap for a Postgres checkpointer (langgraph-checkpoint-postgres) to resume after restarts.
    return g.compile(checkpointer=InMemorySaver())
