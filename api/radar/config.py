"""Application settings, loaded from the environment (and a local .env file).

Secrets never live in the repo. Locally they come from a git-ignored `.env`;
in production they come from Secret Manager. See `.env.example` for the keys.
"""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Postgres (with pgvector). Matches docker-compose defaults for local dev.
    database_url: str = "postgresql+psycopg://radar:radar@localhost:5432/radar"

    # App metadata
    app_name: str = "AI Research Radar"
    environment: str = "local"


settings = Settings()
