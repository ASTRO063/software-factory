"""Run events: persisted to the DB and fanned out to live SSE subscribers (in-process)."""

import asyncio
from collections import defaultdict

from app.db import SessionLocal
from app.models import RunEvent
from app.schemas import RunEventOut

_subscribers: dict[int, set[asyncio.Queue]] = defaultdict(set)


async def emit(run_id: int, stage: str, type: str, **payload) -> None:
    async with SessionLocal() as session:
        event = RunEvent(run_id=run_id, stage=stage, type=type, payload=payload)
        session.add(event)
        await session.commit()
        await session.refresh(event)
    data = RunEventOut.model_validate(event).model_dump(mode="json")
    for q in list(_subscribers[run_id]):
        q.put_nowait(data)


def subscribe(run_id: int) -> asyncio.Queue:
    q: asyncio.Queue = asyncio.Queue()
    _subscribers[run_id].add(q)
    return q


def unsubscribe(run_id: int, q: asyncio.Queue) -> None:
    _subscribers[run_id].discard(q)
