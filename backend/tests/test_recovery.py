"""A backend restart must not leave runs, requests or project jobs stuck."""

import asyncio

from test_pipeline import run_app, wait_for

from app.db import SessionLocal
from app.models import JobStatus, Project, ProjectKind, Request, RequestStatus, Run, RunStatus
from worker import runner


def test_startup_fails_leftover_work_and_allows_a_rerun():
    async def scenario(c):
        async with SessionLocal() as db:
            project = Project(name="p", kind=ProjectKind.new_app, template="none",
                              brief_status=JobStatus.running, suggest_status=JobStatus.running)
            db.add(project)
            await db.flush()
            cases = [  # (status of the last run, expected run status, expected request status)
                (RunStatus.running, "failed", "failed"),
                (RunStatus.queued, "failed", "failed"),
                (RunStatus.pr_open, "pr_open", "pr_open"),  # died before the request was updated
            ]
            ids = []
            for status, *_ in cases:
                request = Request(project_id=project.id, title="t", body="b",
                                  status=RequestStatus.in_progress)
                db.add(request)
                await db.flush()
                db.add(Run(request_id=request.id, status=status))
                ids.append(request.id)
            untouched = Request(project_id=project.id, title="t", body="b")
            db.add(untouched)
            await db.commit()

        assert (await c.post(f"/api/requests/{ids[0]}/run")).status_code == 409  # stuck

        await runner.recover_interrupted()

        for request_id, (_, run_status, request_status) in zip(ids, cases, strict=True):
            got = (await c.get(f"/api/requests/{request_id}")).json()
            assert (got["runs"][-1]["status"], got["status"]) == (run_status, request_status)
        assert (await c.get(f"/api/requests/{untouched.id}")).json()["status"] == "backlog"
        p = (await c.get(f"/api/projects/{project.id}")).json()
        assert p["brief_status"] == p["suggest_status"] == "failed"
        assert p["brief_error"] == p["suggest_error"] == runner.INTERRUPTED

        run = await c.post(f"/api/requests/{ids[0]}/run")
        assert run.status_code == 201
        done = await wait_for(c, f"/api/runs/{run.json()['id']}",
                              lambda d: d["status"] not in ("queued", "running"))
        assert done["status"] == "pr_open"

    run_app(scenario)


def test_user_cancel_and_shutdown_are_told_apart():
    async def start(c, project_id):
        r = (await c.post("/api/requests", json={
            "project_id": project_id, "title": "t", "body": "b", "run": True})).json()
        run_id = r["runs"][0]["id"]
        await wait_for(c, f"/api/runs/{run_id}", lambda d: d["status"] == "running")
        return run_id

    async def scenario(c):
        project = (await c.post("/api/projects", json={
            "name": "p", "kind": "new_app", "template": "none"})).json()
        by_user = await start(c, project["id"])
        assert (await c.post(f"/api/runs/{by_user}/cancel")).status_code == 202
        by_shutdown = await start(c, project["id"])
        task = runner._tasks[by_shutdown]
        task.cancel()  # what the event loop does to open tasks when the server stops
        await asyncio.gather(task, return_exceptions=True)

        for run_id, status, error in ((by_user, "cancelled", "Cancelled by user"),
                                      (by_shutdown, "failed", runner.INTERRUPTED)):
            run = await wait_for(c, f"/api/runs/{run_id}", lambda d: d["ended_at"])
            assert (run["status"], run["error"]) == (status, error)
        assert not runner._user_cancelled

    run_app(scenario)
