"""App settings, read from environment variables and .env (see .env.example)."""
import os
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT / ".env", extra="ignore")

    llm_provider: str = "gemini"
    gemini_api_key: str = ""
    gemini_model: str = ""
    openrouter_api_key: str = ""
    openrouter_model: str = "google/gemini-3.5-flash-lite"
    anthropic_api_key: str = ""
    anthropic_model: str = ""
    openai_api_key: str = ""
    openai_model: str = ""

    llm_max_requests_per_minute: int = 10
    llm_max_retries: int = 5
    llm_cache: bool = True
    llm_cache_path: Path = ROOT / "data" / "llm_cache.sqlite"

    db_path: Path = ROOT / "data" / "shop.db"

    # Tracing: LangSmith is optional (may be blocked); the local event log is always on.
    langsmith_tracing: bool = False
    langsmith_api_key: str = ""
    langsmith_project: str = "shophelp-agent"
    events_log: Path = ROOT / "data" / "logs" / "events.jsonl"
    refund_approval_threshold: float = 200.0  # refunds above this need staff approval
    cors_origins: list[str] = ["http://localhost:5280"]  # the Vite dev server (frontend/vite.config.ts)
    staff_token: str = ""  # required in X-Staff-Token for POST /approvals; empty = approvals disabled
    api_host: str = "127.0.0.1"
    api_port: int = 8000
    frontend_dist: Path = ROOT / "frontend" / "dist"  # served at / when built (npm run build)

    eval_split: str = "test"      # tau3 split: test (40), train (74) or base (all 114)
    eval_task_count: int = 15     # first N tasks of the split
    eval_task_ids: str = ""       # comma-separated ids; overrides split and count
    eval_trials: int = 3



def apply_tracing_env(s: Settings) -> bool:
    """LangSmith reads os.environ, not our .env: export its settings when tracing is on."""
    if not (s.langsmith_tracing and s.langsmith_api_key):
        return False
    os.environ.update(LANGSMITH_TRACING="true", LANGSMITH_API_KEY=s.langsmith_api_key,
                      LANGSMITH_PROJECT=s.langsmith_project)
    return True


settings = Settings()
apply_tracing_env(settings)
