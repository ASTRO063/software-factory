import re

from fastapi import APIRouter, HTTPException

from worker import tracing

router = APIRouter(prefix="/traces", tags=["traces"])


@router.get("")
async def list_traces():
    """Local traces, newest first: one per job (run-N, project-N-brief, project-N-suggest)."""
    return tracing.list_traces()


@router.get("/{name}")
async def get_trace(name: str):
    if not re.fullmatch(r"[\w-]+", name):
        raise HTTPException(404, "Trace not found")
    records = tracing.read_trace(name)
    if records is None:
        raise HTTPException(404, "Trace not found")
    return records
