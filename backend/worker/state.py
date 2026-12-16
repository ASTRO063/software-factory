from typing import TypedDict


class RunState(TypedDict, total=False):
    """Shared state that flows between LangGraph nodes (must stay JSON-serializable)."""

    run_id: int
    title: str
    request: str
    spec: str  # Planner output: spec, acceptance criteria, task list
    attempts: int  # Coder attempts so far
    max_attempts: int
    cost_usd: float
    max_cost_usd: float
    test_passed: bool
    test_output: str
    review_approved: bool
    review_notes: str
    feedback: str  # what the Coder should fix on the next attempt
    pr_url: str
    failed_reason: str
