from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_prefix="FACTORY_", extra="ignore")

    # SQLite for zero-setup local dev; set to postgresql+asyncpg://... in docker-compose.
    database_url: str = "sqlite+aiosqlite:///./factory.db"
    # Where each run gets its own checkout of the target repo.
    workspaces_dir: Path = Path("./workspaces")
    cors_origins: list[str] = ["http://localhost:3000"]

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
