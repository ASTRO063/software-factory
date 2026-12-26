import logging
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import auth as auth_api
from app.api import projects, requests, runs, traces
from app.auth import check_origin, current_user
from app.config import settings
from app.db import init_db
from worker.runner import recover_interrupted

# Agent steps are also printed to the server console (full detail lives in traces/*.jsonl).
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")
logging.getLogger("factory.trace").setLevel(logging.INFO)


@asynccontextmanager
async def lifespan(_: FastAPI):
    await init_db()
    await recover_interrupted()
    settings.workspaces_dir.mkdir(parents=True, exist_ok=True)
    yield


app = FastAPI(
    title="Software Factory", lifespan=lifespan, dependencies=[Depends(check_origin)]
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_methods=["*"],
    allow_headers=["*"],
    allow_credentials=True,  # the login cookie
)

app.include_router(auth_api.router, prefix="/api")
# Everything else needs a login; all members can see and do everything.
for r in (projects.router, requests.router, runs.router, traces.router):
    app.include_router(r, prefix="/api", dependencies=[Depends(current_user)])


@app.get("/api/health")
async def health():
    return {"ok": True}
