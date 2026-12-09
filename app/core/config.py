"""All configuration comes from environment variables (or a local .env file)."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "FlowSight"
    app_env: str = "local"
    github_url: str = "https://github.com/tejo1080p/FlowSight"
    guide_url: str = "https://github.com/tejo1080p/FlowSight/blob/main/GUIDE.md"

    # Database: owner connection (migrations, cache, reports) and read-only connection (agent SQL)
    database_url: str = "sqlite:///./local.db"
    readonly_database_url: str | None = None

    # LLM providers
    groq_api_key: str | None = None
    gemini_api_key: str | None = None
    groq_model: str = "openai/gpt-oss-120b"
    groq_fast_model: str = "openai/gpt-oss-20b"
    gemini_model: str = "gemini-3.8-flash"
    gemini_lite_model: str = "gemini-3.5-flash-lite"
    llm_timeout_s: int = 30
    llm_cache_enabled: bool = True

    # SQL safety
    sql_row_limit: int = 200
    sql_timeout_ms: int = 10_000
    sql_max_retries: int = 2

    # Web
    storage_secret: str = "change-me-in-production"
    cors_origins: list[str] = []
    ask_rate_limit: str = "10/minute"
    max_question_chars: int = 500


@lru_cache
def get_settings() -> Settings:
    return Settings()
