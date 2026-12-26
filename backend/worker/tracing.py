"""Local tracing: every agent step of every job, appended to one JSONL file per job.

A trace is named after its job (run-12, project-3-brief, project-3-suggest). Each line is a span
event: agent_start, text, thinking, tool_use, tool_result, agent_end. Nothing leaves the machine.
"""

import json
import logging
import time
from datetime import UTC, datetime
from pathlib import Path

from app.config import settings

log = logging.getLogger("factory.trace")

# Tool results can be whole files; keep traces readable and bounded.
MAX_FIELD_CHARS = 8000


def _clip(value):
    if isinstance(value, str):
        return value if len(value) <= MAX_FIELD_CHARS else value[:MAX_FIELD_CHARS] + f"… [{len(value)} chars]"
    if isinstance(value, dict):
        return {k: _clip(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_clip(v) for v in value]
    return value


def trace_path(name: str) -> Path:
    return settings.traces_dir / f"{name}.jsonl"


class Trace:
    def __init__(self, name: str, stage: str):
        self.name = name
        self.stage = stage
        self.started = time.monotonic()
        self.tool_started: dict[str, float] = {}
        settings.traces_dir.mkdir(parents=True, exist_ok=True)

    def write(self, type: str, **data) -> dict:
        record = {
            "ts": datetime.now(UTC).isoformat(),
            "trace": self.name,
            "stage": self.stage,
            "type": type,
            "elapsed_ms": int((time.monotonic() - self.started) * 1000),
            **_clip(data),
        }
        if type == "tool_use":
            self.tool_started[data.get("id", "")] = time.monotonic()
        elif type == "tool_result" and data.get("tool_use_id") in self.tool_started:
            started = self.tool_started.pop(data["tool_use_id"])
            record["duration_ms"] = int((time.monotonic() - started) * 1000)
        with trace_path(self.name).open("a") as f:
            f.write(json.dumps(record, default=str) + "\n")
        log.info("[%s/%s] %s %s", self.name, self.stage, type, _summary(type, record))
        return record


def _summary(type: str, r: dict) -> str:
    if type == "tool_use":
        return f"{r.get('name')} {json.dumps(r.get('input'), default=str)[:200]}"
    if type == "tool_result":
        return f"{'ERROR ' if r.get('is_error') else ''}{r.get('duration_ms', '?')}ms"
    if type == "agent_end":
        return f"${r.get('cost_usd', 0):.4f} {r.get('num_turns')} turns {r.get('duration_ms')}ms"
    if type == "agent_start":
        return f"model={r.get('model')} tools={r.get('tools')}"
    return ""


def list_traces() -> list[dict]:
    if not settings.traces_dir.is_dir():
        return []
    out = []
    for p in sorted(settings.traces_dir.glob("*.jsonl"), key=lambda p: p.stat().st_mtime, reverse=True):
        st = p.stat()
        out.append({"name": p.stem, "updated_at": datetime.fromtimestamp(st.st_mtime, UTC).isoformat(),
                    "size": st.st_size})
    return out


def read_trace(name: str) -> list[dict] | None:
    p = trace_path(name)
    if p.parent.resolve() != settings.traces_dir.resolve() or not p.is_file():
        return None
    return [json.loads(line) for line in p.read_text().splitlines() if line.strip()]
