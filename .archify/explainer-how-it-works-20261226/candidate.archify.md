# How does Software Factory work, and who can do what? {#factory-overview}

A request becomes a pull request through **a five-stage pipeline running inside the API process**. There is **no login or permission check** on any endpoint.

- The web UI calls a FastAPI backend, which stores its records in four tables.[](source:models)
- A run plans, codes, tests, reviews and then opens a PR. Failed tests or reviews loop back to coding.[](source:routing)
- Anyone who can reach the backend can start runs and set shell commands that it executes.[](source:prepare)

@answer scope="Backend at commit 838868f, plus the uncommitted trace endpoints"
@meta locale=en
@source main title="API setup" path=backend/app/main.py lines=1:32
@source models title="Database models" path=backend/app/models.py lines=52:132
@source db title="Database session" path=backend/app/db.py lines=1:31
@source launch title="Launch a run" path=backend/worker/runner.py lines=36:55
@source execute title="Execute a run" path=backend/worker/runner.py lines=76:140
@source prompt title="Brief added to the prompt" path=backend/worker/graph.py lines=30:34
@source routing title="Stage routing" path=backend/worker/graph.py lines=113:141
@source tester title="Tester stage" path=backend/worker/graph.py lines=64:77
@source prepare title="Prepare a workspace" path=backend/worker/workspace.py lines=24:68
@source publish title="Push and open a PR" path=backend/worker/workspace.py lines=92:104
@source projects title="Project endpoints" path=backend/app/api/projects.py lines=17:107
@source requests title="Request endpoints" path=backend/app/api/requests.py lines=22:85
@source runs title="Run endpoints" path=backend/app/api/runs.py lines=19:107

## Which services are involved? {#services}

@architecture id=service-map title="Software Factory services"
| ui | Next.js UI | frontend |
| api | FastAPI API | backend | source:main |
| runner | Pipeline runner | backend | source:execute |
| store | SQL database | database | source:db |
| claude | Claude agents | external |
| github | Git and GitHub | external | source:publish |
| ui > api | REST and SSE |
| api > store | read/write |
| api > runner | start task |
| runner > store | save progress |
| runner > claude | run stages |
| runner > github | push, open PR | emphasis |

The runner is an `asyncio` task inside the API process, not a separate service.[](source:launch) The database defaults to SQLite; Postgres is optional.

## What happens during a run? {#pipeline}

@workflow id=run-flow title="Run pipeline"
| plan | Planner | backend |
| code | Coder | backend |
| test | Tests pass? | backend | source:tester |
| review | Review approved? | backend |
| publish | Publisher opens PR | external | source:publish |
| fail | Run fails | security |
| plan > code | |
| code > test | |
| test > review | yes |
| review > publish | yes | emphasis |
| test > code | retry | dashed |
| review > code | retry | dashed |
| test > fail | no budget |
| review > fail | no budget |

A retry needs both attempts and money left.[](source:routing) Defaults are 5 attempts, $5 and 30 minutes per run. If the project has a test command, its exit code decides whether tests passed.[](source:tester)

## How is the data modelled? {#data}

@erd id=data-model title="Core tables"
| entity projects | projects |
| entity requests | requests |
| entity runs | runs |
| entity run_events | run_events |
| projects.id | int | pk |
| projects.name | string | uk |
| projects.kind | enum |
| projects.repo_url | string |
| projects.local_path | string |
| projects.test_command | string |
| projects.brief | text |
| projects.brief_reviewed | bool |
| requests.id | int | pk |
| requests.project_id | int | fk | projects.id |
| requests.title | string |
| requests.status | enum |
| requests.priority | enum |
| requests.labels | json |
| runs.id | int | pk |
| runs.request_id | int | fk | requests.id |
| runs.status | enum |
| runs.stage | string |
| runs.attempts | int |
| runs.cost_usd | float |
| runs.pr_url | string |
| run_events.id | int | pk |
| run_events.run_id | int | fk | runs.id |
| run_events.stage | string |
| run_events.type | string |
| run_events.payload | json |
| requests > projects | many:one | belongs to |
| runs > requests | many:one | executes |
| run_events > runs | many:one | logs |

The diagram shows keys and the main columns, not every column.[](source:models) There is no users table, so no record says who created or started anything.

## Who can call each endpoint? {#access}

| Endpoints under `/api` | What they allow | Login or role |
| --- | --- | --- |
| `GET /projects`, `GET /projects/{id}` | Read projects and briefs | None |
| `POST /projects`, `PATCH /projects/{id}` | Set repo, paths and shell commands | None {bad:High impact} |
| `POST /projects/{id}/brief`, `POST /projects/{id}/suggest` | Start paid agent jobs | None {caution:Spends money} |
| `GET /requests`, `GET /requests/{id}` | Read the backlog | None |
| `POST /requests`, `PATCH /requests/{id}`, `DELETE /requests/{id}` | Change the backlog; creating can start a run | None |
| `POST /requests/{id}/run` | Start a run that can open a PR | None {bad:High impact} |
| `GET /runs`, `GET /runs/{id}`, `GET /runs/{id}/events`, `GET /runs/{id}/stream`, `GET /dashboard` | Read run history and live logs | None |
| `POST /runs/{id}/cancel` | Stop any active run | None |
| `GET /traces`, `GET /traces/{name}` | Read agent traces (uncommitted code) | None |
| `GET /health` | Health check | None |

Handlers check that records exist and that states are valid, but never who is calling.[](source:projects)[](source:requests)[](source:runs) The CORS setting limits which websites browsers trust. It does not authenticate callers.[](source:main)

Outbound access uses the host's own credentials: its Git and `gh` login for GitHub, and an API key or `ant` login for Claude.

## What should be fixed first? {#gaps}

@steps id=gap-list
| gap-auth | Add login before hosting | The README already lists this gap. Until then, keep the backend on localhost. |
| gap-shell | Quote repository values | `repo_url` and `default_branch` go into shell commands unquoted, so a crafted value can run other commands. |
| gap-brief | Enforce brief review | Every run receives the brief even when `brief_reviewed` is false. |
| gap-restart | Recover runs after a restart | Tasks live in memory. A restart can leave a run marked `running` with nothing working on it. |
| gap-merged | Track merged PRs | `merged` exists as a run status, but no backend code sets it. |

Evidence: shell values[](source:prepare), brief[](source:prompt), in-memory tasks[](source:launch). These come from reading the code; none was reproduced.
