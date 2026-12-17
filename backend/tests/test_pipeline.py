"""End-to-end flows with fake agents (no LLM, no push): backlog, runs, brief, suggestions."""

import asyncio
import os
import shutil
import subprocess
from pathlib import Path

os.environ.update(
    FACTORY_DATABASE_URL="sqlite+aiosqlite:///./test.db",
    FACTORY_AGENTS_ENABLED="false",
    FACTORY_PUBLISH_ENABLED="false",
    FACTORY_WORKSPACES_DIR="./test-workspaces",
)

import httpx
import pytest

from app.db import Base, engine
from app.main import app
from worker.project_jobs import parse_suggestions
from worker.workspace import sh


@pytest.fixture(autouse=True)
def clean():
    shutil.rmtree("test-workspaces", ignore_errors=True)
    yield
    shutil.rmtree("test-workspaces", ignore_errors=True)


@pytest.fixture
def local_repo(tmp_path):
    """A tiny git repo the factory can clone, standing in for GitHub."""
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / "README.md").write_text("# demo\n")
    for cmd in ("git init -q -b main", "git add -A",
                "git -c user.name=t -c user.email=t@t commit -qm init"):
        subprocess.run(cmd, shell=True, cwd=repo, check=True)
    return str(repo)


def run_app(scenario):
    async def go():
        async with engine.begin() as conn:  # fresh schema per test
            await conn.run_sync(Base.metadata.drop_all)
        async with app.router.lifespan_context(app):
            transport = httpx.ASGITransport(app=app)
            async with httpx.AsyncClient(transport=transport, base_url="http://t") as c:
                try:
                    await scenario(c)
                finally:
                    await asyncio.sleep(0.5)  # let background jobs finish writing
                    await engine.dispose()  # the test DB file is deleted between tests

    asyncio.run(go())


async def wait_for(c, url, done):
    for _ in range(100):
        data = (await c.get(url)).json()
        if done(data):
            return data
        await asyncio.sleep(0.1)
    raise AssertionError(f"timed out waiting on {url}: {data}")


def test_backlog_request_runs_to_pr():
    async def scenario(c):
        p = await c.post("/api/projects", json={
            "name": "demo", "kind": "new_app", "template": "none", "test_command": "true",
        })
        assert p.status_code == 201, p.text
        r = await c.post("/api/requests", json={
            "project_id": p.json()["id"], "title": "Hello", "body": "Say hello",
            "priority": "high", "labels": ["ui"],
        })
        assert r.status_code == 201, r.text
        req = r.json()
        assert req["status"] == "backlog" and req["runs"] == []  # saved, not started

        patched = await c.patch(f"/api/requests/{req['id']}", json={"status": "ready"})
        assert patched.json()["status"] == "ready"

        run = (await c.post(f"/api/requests/{req['id']}/run")).json()
        run = await wait_for(c, f"/api/runs/{run['id']}",
                             lambda d: d["status"] not in ("queued", "running"))
        assert run["status"] == "pr_open", run
        req = (await c.get(f"/api/requests/{req['id']}")).json()
        assert req["status"] == "pr_open" and len(req["runs"]) == 1
        stages = {e["stage"] for e in (await c.get(f"/api/runs/{run['id']}/events")).json()}
        assert {"planner", "coder", "tester", "reviewer", "publisher"} <= stages
        dash = (await c.get("/api/dashboard")).json()
        assert dash["prs_awaiting_review"] == 1 and dash["backlog"] == 0

    run_app(scenario)


def test_save_and_run_immediately():
    async def scenario(c):
        p = (await c.post("/api/projects", json={
            "name": "demo", "kind": "new_app", "template": "none"})).json()
        req = (await c.post("/api/requests", json={
            "project_id": p["id"], "title": "Now", "body": "x", "run": True})).json()
        assert req["status"] == "in_progress" and len(req["runs"]) == 1

    run_app(scenario)


def test_brief_then_suggestions_land_in_backlog(local_repo):
    async def scenario(c):
        p = await c.post("/api/projects", json={
            "name": "existing", "kind": "existing", "repo_url": local_repo})
        assert p.status_code == 201, p.text
        pid = p.json()["id"]
        # Suggestions are refused until a brief exists.
        project = await wait_for(c, f"/api/projects/{pid}",
                                 lambda d: d["brief_status"] != "running")
        assert project["brief_status"] == "idle", project
        assert "## Purpose" in project["brief"] and project["brief_reviewed"] is False

        edited = (await c.patch(f"/api/projects/{pid}", json={
            "brief": project["brief"] + "\nEdited by a person.", "brief_reviewed": True})).json()
        assert edited["brief_reviewed"] is True

        assert (await c.post(f"/api/projects/{pid}/suggest")).status_code == 202
        await wait_for(c, f"/api/projects/{pid}", lambda d: d["suggest_status"] != "running")
        reqs = (await c.get(f"/api/requests?project_id={pid}&label=suggested")).json()
        assert len(reqs) == 2
        assert all(r["status"] == "backlog" for r in reqs)
        assert {r["priority"] for r in reqs} == {"high", "medium"}

    run_app(scenario)


def test_suggest_requires_brief():
    async def scenario(c):
        p = (await c.post("/api/projects", json={
            "name": "n", "kind": "new_app", "template": "none"})).json()
        assert (await c.post(f"/api/projects/{p['id']}/suggest")).status_code == 409

    run_app(scenario)


def test_parse_suggestions_tolerates_prose():
    text = 'Here you go:\n```json\n[{"title": "A", "body": "b"}, {"nope": 1}]\n```\nThanks'
    assert [i["title"] for i in parse_suggestions(text)] == ["A"]


def test_local_path_runs_in_a_worktree(local_repo, tmp_path):
    async def scenario(c):
        bad = await c.post("/api/projects", json={
            "name": "bad", "kind": "existing", "local_path": str(tmp_path / "nope")})
        assert bad.status_code == 422
        p = await c.post("/api/projects", json={
            "name": "local", "kind": "existing", "local_path": local_repo})
        assert p.status_code == 201, p.text
        pid = p.json()["id"]
        await wait_for(c, f"/api/projects/{pid}", lambda d: d["brief_status"] != "running")
        r = (await c.post("/api/requests", json={
            "project_id": pid, "title": "Local change", "body": "x", "run": True})).json()
        done = await wait_for(c, f"/api/requests/{r['id']}",
                              lambda d: d["status"] not in ("in_progress", "ready"))
        assert done["status"] == "pr_open", done
        branches = (await sh("git branch --list 'factory/*'", cwd=Path(local_repo))).output
        assert "factory/run-" in branches  # the branch lives in the user's own repo

    run_app(scenario)
