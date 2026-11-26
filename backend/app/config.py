"""Application configuration via pydantic-settings.

All runtime configuration is loaded from environment variables (with a `.env`
file fallback during development). Do NOT commit real secrets — use `.env.example`
as the documented template.
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ---- Core ----
    secret_key: str = Field(..., min_length=32)
    encryption_key: str = Field(..., min_length=32)
    environment: str = "development"
    log_level: str = "INFO"
    allowed_origins: str = "http://localhost:5173"

    # ---- Database ----
    database_url: str = "sqlite+aiosqlite:///./transcribe.db"

    # ---- Redis / Celery ----
    redis_url: str = "redis://localhost:6379/0"
    celery_broker_url: str = "redis://localhost:6379/1"
    celery_result_backend: str = "redis://localhost:6379/2"
    celery_task_always_eager: bool = False  # set true for local dev w/o Redis

    # ---- External binaries ----
    ffmpeg_path: str | None = None   # if set, prepended to PATH for ffmpeg/ffprobe lookup

    # ---- Storage ----
    upload_dir: Path = Path("./uploads")
    max_upload_size_mb: int = 2048
    chroma_persist_dir: Path = Path("./chroma_data")

    # ---- Auth ----
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    refresh_token_expire_days: int = 14

    # ---- Transcription engine defaults ----
    whisper_model_size: str = "base"
    whisper_device: str = "cpu"
    whisper_compute_type: str = "int8"
    openai_api_key: str | None = None
    hf_api_token: str | None = None

    # ---- Embedding ----
    embedding_model: str = "all-MiniLM-L6-v2"

    # ---- LLM defaults ----
    llm_provider: str = "nvidia"
    llm_api_key: str = ""
    llm_base_url: str = "https://integrate.api.nvidia.com/v1"
    llm_model: str = "meta/llama-3.1-8b-instruct"
    llm_temperature: float = 0.7
    llm_max_tokens: int = 4096

    # ---- Quotas ----
    free_tier_max_transcriptions: int = 5
    free_tier_max_minutes: float = 30.0

    @field_validator("allowed_origins")
    @classmethod
    def _strip_origins(cls, v: str) -> str:
        return ",".join(o.strip() for o in v.split(",") if o.strip())

    @property
    def cors_origins(self) -> list[str]:
        return [o for o in self.allowed_origins.split(",") if o]

    @property
    def is_production(self) -> bool:
        return self.environment.lower() == "production"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    s = Settings()  # type: ignore[call-arg]
    s.upload_dir.mkdir(parents=True, exist_ok=True)
    s.chroma_persist_dir.mkdir(parents=True, exist_ok=True)
    return s


settings = get_settings()
