"""End-to-end run with fake agents: API -> LangGraph pipeline -> local branch (no LLM, no push)."""

import asyncio
import os

os.environ.update(
    FACTORY_DATABASE_URL="sqlite+aiosqlite:///./test.db",
    FACTORY_AGENTS_ENABLED="false",
    FACTORY_PUBLISH_ENABLED="false",
    FACTORY_WORKSPACES_DIR="./test-workspaces",
)

import httpx
import pytest

from app.main import app


@pytest.fixture(autouse=True)
def clean():
    import shutil

    for p in ("test.db",):
        if os.path.exists(p):
            os.remove(p)
    shutil.rmtree("test-workspaces", ignore_errors=True)
    yield
    shutil.rmtree("test-workspaces", ignore_errors=True)


def test_full_run_with_fake_agents():
    async def go():
        async with app.router.lifespan_context(app):
            transport = httpx.ASGITransport(app=app)
            async with httpx.AsyncClient(transport=transport, base_url="http://t") as c:
                p = await c.post("/api/projects", json={
                    "name": "demo", "kind": "new_app", "template": "none", "test_command": "true",
                })
                assert p.status_code == 201, p.text
                r = await c.post("/api/requests", json={
                    "project_id": p.json()["id"], "title": "Hello", "body": "Say hello",
                })
                assert r.status_code == 201, r.text
                run_id = r.json()["id"]
                for _ in range(100):
                    run = (await c.get(f"/api/runs/{run_id}")).json()
                    if run["status"] not in ("queued", "running"):
                        break
                    await asyncio.sleep(0.1)
                assert run["status"] == "pr_open", run
                assert run["attempts"] == 1
                stages = [e["stage"] for e in (await c.get(f"/api/runs/{run_id}/events")).json()]
                for s in ("planner", "coder", "tester", "reviewer", "publisher"):
                    assert s in stages
                dash = (await c.get("/api/dashboard")).json()
                assert dash["prs_awaiting_review"] == 1

    asyncio.run(go())
