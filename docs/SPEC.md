# Software Factory — Feature Spec (v0.1)

Internal team tool that turns a written request into a reviewed-ready Pull Request, fully automatically.
Humans touch it twice: **write the request** and **review the final PR**.

## Decisions
| Topic | Decision |
|---|---|
| Users | Internal team (shared workspace, simple login) |
| Scope | New apps from scratch **and** features/fixes in existing repos |
| Autonomy | Fully automatic; the only human gate is the final PR review |
| Frontend | Next.js (App Router) + TypeScript + Tailwind + shadcn/ui |
| Backend | Python FastAPI; SQLite locally (Postgres optional), runs as in-process tasks locally → Redis queue + workers when hosted |
| Orchestration | LangGraph (Python) — pipeline state graph, retry edges, checkpointing (Postgres) |
| Agents | Claude Agent SDK (Python) — runs inside Coder / Tester / Reviewer nodes |
| Runtime | Local first (docker-compose); hosting later |

## How a run works
```
Request ─► Planner ─► Coder ─► Tester ─► Reviewer ─► PR opened
                        ▲         │          │
                        └─ fix ◄──┴──────────┘   (auto-retry loop, max N attempts)
```
1. **Planner** reads the request + repo, writes a spec, acceptance criteria and a task list.
2. **Coder** implements tasks in an isolated git worktree / container.
3. **Tester** writes and runs tests; failures go back to Coder automatically.
4. **Reviewer** (AI) checks the diff against the spec, security and conventions; issues go back to Coder.
5. **Publisher** pushes a branch and opens a PR with spec, test report, cost and run link.
6. If the retry budget runs out, the run is marked **Failed** with a reason; no partial PR (configurable: open as draft).

### Orchestration vs. agents (hybrid)
- **LangGraph** owns the workflow: each stage is a node, the fix loops are conditional edges, the
  shared `RunState` (spec, tasks, attempt count, test results, review notes, cost) flows between nodes,
  and a Postgres checkpointer lets a run resume after a crash or restart.
- **Claude Agent SDK** does the work inside a node: file edits, shell commands, search, sub-agents,
  context compaction, scoped to the run's sandbox via allowed tools / permission settings.
- Each node is behind a small `StageAgent` interface, so one stage can later use a different
  model or plain LangChain call (e.g. a cheaper model for the Planner) without changing the graph.
- Observability: every node and agent step emits `RunEvent`s (live UI); LangSmith tracing optional.

## MVP features
1. **Auth & team** — email/password or GitHub login, all members see all projects.
2. **Projects**
   - *Existing repo*: connect GitHub repo, default branch, install/test/lint commands.
   - *New app*: choose a template (Next.js app, FastAPI service, full-stack) → factory creates the repo.
   - Project settings: conventions doc (like CLAUDE.md), secrets/env vars, budgets.
3. **Requests backlog** — requests are saved like tickets: title, description, source link, priority
   (low/medium/high/urgent), labels and a status (Backlog → Ready → In progress → PR open → Done / Failed).
   Save to the backlog or save & run now; Run / Re-run any backlog, ready or failed request.
   The project board shows requests by status, highest priority first.
3a. **Project brief** (existing repos) — on connect, a read-only *repo analyst* agent writes a brief
   (purpose, stack, structure, install/test commands, conventions, risky areas). A person reviews and
   edits it ("Needs review" until marked reviewed); every run gets it as context. Regenerate any time.
3b. **Feature suggestions** (optional) — "Suggest features" asks an agent, using the brief and the code,
   for improvements; they land in the backlog labelled `suggested` with a priority. Nothing runs until a
   person clicks Run.
4. **Automatic pipeline** — stages above, run in a sandbox, retries with limits on attempts, time and cost.
5. **Live run view** — stage graph, streaming agent log, files changed, test results. Read-only (no approvals), with a **Cancel** button.
6. **PR output** — branch, PR description template, link back to run.
7. **Run history** — status, duration, tokens/cost, PR link, filters.
8. **Dashboard** — runs in progress, PRs awaiting review, success rate, spend this week.
9. **Notifications** — in-app + optional Slack webhook on PR opened / run failed.

## Later
- Re-run with feedback from PR review comments (auto-fix review comments)
- Parallel runs & queue priorities
- Preview deployments per PR
- Custom pipeline stages / pipeline editor
- Linear/Jira intake
- Roles, audit log, hosted deployment

## Safety guardrails (since it's fully automatic)
- Every run in its own sandbox; no access to prod secrets.
- Agents never push to default branch, never merge.
- Per-run budget caps (attempts, minutes, $).
- Allow-list of commands per project.

## Screens
1. **Dashboard** — KPIs, active runs, PRs awaiting review.
2. **Projects** — list + "New project" (Existing repo / New app).
3. **Project → Requests board** — columns: Queued · Running · PR Open · Merged · Failed.
4. **New request** — form, select project, submit → run starts.
5. **Run detail** — pipeline graph, live log, diff, tests, cost; PR link when done.
6. **Settings** — team, GitHub connection, API keys, defaults.

## Proposed repo layout
```
software-factory/
  frontend/      Next.js app
  backend/
    app/         FastAPI app (api/, models, schemas, events)
    worker/      LangGraph pipeline (graph.py) + Claude Agent SDK stage agents (agents/)
  templates/     new-app starter templates
  docker-compose.yml   (optional Postgres)
  docs/
```

## Data model (first cut)
- `User`, `Project(repo_url, local_path, kind, commands, conventions, budgets)`
- **Local path (optional):** an existing-repo project may point at a local checkout. Runs then use `git worktree` branches of that repo (`factory/run-N`), so they reuse its remotes, git identity and credentials, and never touch the working copy itself. The repo URL is then optional.
- `Request(project_id, title, body, source, status, priority, labels)`
- `Run(request_id, status, stage, attempts, cost, pr_url, started_at, ended_at)`
- `RunEvent(run_id, stage, type, payload, ts)` — powers live log via SSE/WebSocket
