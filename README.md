# Software Factory

Internal tool that turns a written request into a pull request, fully automatically:
**Planner → Coder → Tester → Reviewer → PR**, with automatic fix loops. Humans only review the PR.

Requests live in a backlog (status, priority, labels). For existing repos the factory writes a project
brief that a person reviews and every run reads, and it can suggest features into the backlog.

- `frontend/`: Next.js UI (dashboard, projects, request board, live run view)
- `backend/app/`: FastAPI API (projects, requests, runs, live events over SSE)
- `backend/worker/`: LangGraph pipeline; each stage runs a Claude Agent SDK agent in the run's workspace
- `templates/`: starter templates for new apps
- `docs/`: [spec](docs/SPEC.md) and [UI mockup](docs/mockup.html)

## Run locally

Prerequisites: Python 3.11+, [uv](https://docs.astral.sh/uv/), Node 20+, `git`, and the GitHub CLI `gh` (logged in) for opening PRs.

Backend (http://localhost:8000, API docs at `/docs`):

```bash
cd backend
cp .env.example .env
uv sync
uv run uvicorn app.main:app --reload
```

Create your login (run it again to add a teammate or reset a password):

```bash
uv run python -m app.create_user you@example.com
```

When hosting over HTTPS, set `FACTORY_COOKIE_SECURE=true` and list the UI's address in `FACTORY_CORS_ORIGINS`.
The UI and API must share a parent domain (or `localhost`) for the login cookie to work.

Frontend (http://localhost:3000):

```bash
cd frontend
cp .env.example .env.local
npm install
npm run dev
```

Agents need Anthropic credentials: run `ant auth login` or set `ANTHROPIC_API_KEY` in `backend/.env`.
To work on the UI without calling Claude or GitHub, set `FACTORY_AGENTS_ENABLED=false` and
`FACTORY_PUBLISH_ENABLED=false` in `backend/.env`.

## Tests

```bash
cd backend && uv run pytest
```

## Local MVP shortcuts (replace before hosting)
- Runs execute as in-process asyncio tasks, so use a single backend process; a restart marks active runs as failed for you to re-run → move to a Redis-backed queue + worker processes.
- LangGraph uses an in-memory checkpointer → `langgraph-checkpoint-postgres`.
- Tables are created on startup → Alembic migrations.
- Tables are created on startup without migrations: after pulling schema changes, delete `backend/factory.db`.
- Login has no roles: every member can see and do everything, including setting the shell commands runs execute.
