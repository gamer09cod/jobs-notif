"""Application settings loaded from environment variables and an optional `.env` file."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime configuration for the job notifier pipeline.

    Environment variables are matched case-insensitively to field names
    (e.g. `RESEND_API_KEY` -> `resend_api_key`).
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    resend_api_key: str = ""
    target_email: str
    from_email: str
    database_path: str = "data/jobs.db"
    dry_run: bool = False


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return a process-wide Settings instance.

    Cached so callers share one validated snapshot. Restart the process
    (or call `get_settings.cache_clear()`) after changing the environment.
    """

    return Settings()
