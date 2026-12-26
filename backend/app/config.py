from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_prefix="FACTORY_", extra="ignore")

    # SQLite for zero-setup local dev; set to postgresql+asyncpg://... in docker-compose.
    database_url: str = "sqlite+aiosqlite:///./factory.db"
    # Where each run gets its own checkout of the target repo.
    workspaces_dir: Path = Path("./workspaces")
    # Local traces of every agent step (JSONL, one file per job); see worker/tracing.py.
    traces_dir: Path = Path("./traces")
    cors_origins: list[str] = ["http://localhost:3000"]
    # How long a login lasts.
    session_days: int = 14
    # Set to true when served over HTTPS, so the login cookie is never sent in the clear.
    cookie_secure: bool = False

    # Default per-run budgets (overridable per project).
    default_max_attempts: int = 5
    default_max_minutes: int = 30
    default_max_cost_usd: float = 5.0

    # Model used by stage agents.
    agent_model: str = "claude-opus-5-5"
    # When False, stage agents are replaced by a fake that only emits events (UI dev / tests).
    agents_enabled: bool = True
    # When False, the publisher skips git push / PR creation.
    publish_enabled: bool = True


settings = Settings()
