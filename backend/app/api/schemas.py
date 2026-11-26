from __future__ import annotations

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field, HttpUrl


# ---- Transcription ------------------------------------------------------


class TranscribeURLRequest(BaseModel):
    url: HttpUrl
    language: str | None = Field(default=None, max_length=16)
    diarize: bool = False


class JobOut(BaseModel):
    id: UUID
    status: str
    progress: int
    source_type: str
    source_url: str | None
    original_filename: str | None
    language: str | None
    duration_seconds: float | None
    error_message: str | None
    created_at: datetime
    completed_at: datetime | None
    result: dict[str, Any] | None = None

    model_config = {"from_attributes": True}


class JobListOut(BaseModel):
    items: list[JobOut]
    total: int
    page: int
    page_size: int


# ---- Usage --------------------------------------------------------------


class UsageOut(BaseModel):
    transcriptions_used: int
    transcriptions_limit: int
    minutes_used: float
    minutes_limit: float


# ---- API keys -----------------------------------------------------------


class APIKeyCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=100)


class APIKeyOut(BaseModel):
    id: UUID
    name: str
    key_prefix: str
    is_active: bool
    created_at: datetime
    last_used_at: datetime | None

    model_config = {"from_attributes": True}


class APIKeyCreateResponse(APIKeyOut):
    key: str  # full key — shown ONCE on creation only


# ---- Search -------------------------------------------------------------


class SearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=1000)
    job_ids: list[UUID] | None = None
    top_k: int = Field(default=10, ge=1, le=50)


class SearchHitOut(BaseModel):
    text: str
    score: float
    job_id: UUID
    speaker: str | None
    start_time: float
    end_time: float


class SearchResponse(BaseModel):
    hits: list[SearchHitOut]


# ---- Chat ---------------------------------------------------------------


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=10_000)
    conversation_id: UUID | None = None
    job_ids: list[UUID] | None = None
    stream: bool = True


class ChatMessageOut(BaseModel):
    id: UUID
    role: str
    content: str
    created_at: datetime

    model_config = {"from_attributes": True}


class ConversationOut(BaseModel):
    id: UUID
    title: str | None
    job_ids: list[Any] | None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


# ---- LLM config ---------------------------------------------------------

Provider = Literal["nvidia", "openai", "openrouter", "ollama", "llamacpp"]


class LLMConfigUpdate(BaseModel):
    provider: Provider
    api_key: str | None = Field(default=None, max_length=512)
    base_url: str | None = Field(default=None, max_length=512)
    model: str = Field(min_length=1, max_length=255)
    temperature: float = Field(default=0.7, ge=0.0, le=2.0)
    max_tokens: int = Field(default=4096, ge=1, le=32_000)


class LLMConfigOut(BaseModel):
    provider: str
    base_url: str | None
    model: str
    temperature: float
    max_tokens: int
    has_api_key: bool


class LLMProvidersOut(BaseModel):
    available: list[str]
    active: str


class LLMTestRequest(BaseModel):
    provider: Provider
    api_key: str | None = None
    base_url: str | None = None
    model: str | None = None
