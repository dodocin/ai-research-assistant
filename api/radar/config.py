"""Application settings, loaded from the environment (and a local .env file).

Secrets never live in the repo. Locally they come from a git-ignored `.env`;
in production they come from Secret Manager. See `.env.example` for the keys.
"""

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Postgres (with pgvector). Matches docker-compose defaults for local dev.
    database_url: str = "postgresql+psycopg://radar:radar@localhost:5432/radar"

    # Where raw ingested files (the source of truth) are kept on disk.
    # Local default; in production this becomes a Cloud Storage bucket (M7).
    storage_dir: Path = Path("storage")

    # Embeddings (M2). 'local' = fastembed ONNX model, no API key, offline.
    # 'fake' = deterministic stand-in used in tests. Hosted providers (Voyage,
    # Gemini) slot in here behind the same Embedder interface.
    embedding_provider: str = "local"
    embedding_model: str = "BAAI/bge-small-en-v1.5"
    embedding_cache_size: int = 4096  # entries in the LRU embedding cache

    # Chunking (M2): passage size and overlap, in characters.
    chunk_max_chars: int = 1000
    chunk_overlap_chars: int = 200

    # Search (M2): how many passages a search returns by default.
    search_default_k: int = 5

    # Ingestion (M5): cap how many items one poll takes from a source, so a large
    # RSS archive doesn't flood the inbox. Feeds are newest-first, so this keeps
    # the most recent ones.
    poll_max_items_per_source: int = 5

    # Grounded chat (M3). The API key is the first real secret — it lives in a
    # git-ignored .env locally, Secret Manager in production, never in the repo.
    anthropic_api_key: str | None = None
    chat_model: str = "claude-opus-5-5"  # set CHAT_MODEL=claude-sonnet-5-5 for cheaper
    chat_max_tokens: int = 1024
    chat_search_k: int = 6  # passages retrieved and handed to the model as context

    # Tagging & summaries (M5). A cheap model does this bulk, low-stakes work
    # while the chat model stays reserved for grounded answers — cost routing.
    tag_model: str = "claude-haiku-5-5"
    tag_max_tokens: int = 400
    tag_excerpt_chars: int = 6000  # how much of a document the tagger reads

    # Reader-specific summaries (M6): how much of a document to summarize.
    summary_excerpt_chars: int = 12000

    # Think modes (M6): Claude for everything here (grounding matters).
    think_model: str = "claude-opus-5-5"
    think_max_tokens: int = 2000
    think_passages_chars: int = 12000

    # The web reader (M4) runs on a different origin, so the browser needs the
    # API to allow it explicitly (CORS). Comma-separated or JSON list in env.
    cors_allow_origins: list[str] = ["http://localhost:3000"]

    # App metadata
    app_name: str = "AI Research Radar"
    environment: str = "local"


settings = Settings()
