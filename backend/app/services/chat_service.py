"""Chat orchestration: build RAG context, call LLM (with the user's saved config)."""
from __future__ import annotations

import uuid
from collections.abc import Generator
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..config import settings
from ..crypto import decrypt_str
from ..db_models import ChatMessage as DBChatMessage
from ..db_models import LLMConfig, User
from ..llm_engine import ChatMessage, chat, stream_chat
from .vector_store import SearchHit, search

_MAX_HISTORY = 10  # last N messages to include
_TOP_K = 10  # segments to retrieve

SYSTEM_PROMPT = """You are a helpful assistant that answers questions about audio/video transcriptions.

You are given retrieved transcript excerpts as context. Each excerpt includes a job id, speaker (if known) and start/end timestamps in seconds.

Guidelines:
- Answer ONLY from the provided context. If the context does not contain the answer, say so honestly.
- When you reference a specific moment, cite the timestamp as [mm:ss].
- Be concise and accurate. Do not invent speakers or quotes."""


@dataclass
class ResolvedLLMConfig:
    provider: str
    api_key: str | None
    base_url: str | None
    model: str
    temperature: float
    max_tokens: int


async def get_user_llm_config(db: AsyncSession, user: User) -> ResolvedLLMConfig:
    result = await db.execute(select(LLMConfig).where(LLMConfig.user_id == user.id))
    cfg = result.scalar_one_or_none()
    if cfg is None:
        return ResolvedLLMConfig(
            provider=settings.llm_provider,
            api_key=settings.llm_api_key or None,
            base_url=settings.llm_base_url,
            model=settings.llm_model,
            temperature=settings.llm_temperature,
            max_tokens=settings.llm_max_tokens,
        )
    api_key = decrypt_str(cfg.api_key_encrypted) if cfg.api_key_encrypted else None
    return ResolvedLLMConfig(
        provider=cfg.provider,
        api_key=api_key,
        base_url=cfg.base_url,
        model=cfg.model,
        temperature=cfg.temperature,
        max_tokens=cfg.max_tokens,
    )


def _fmt_time(seconds: float) -> str:
    s = int(round(seconds))
    return f"{s // 60:02d}:{s % 60:02d}"


def build_context_block(hits: list[SearchHit]) -> str:
    if not hits:
        return "(No relevant transcript context found.)"
    lines: list[str] = []
    for i, hit in enumerate(hits, start=1):
        speaker = hit.metadata.get("speaker") or "Unknown"
        start = float(hit.metadata.get("start_time", 0.0))
        end = float(hit.metadata.get("end_time", 0.0))
        job = hit.metadata.get("job_id", "?")
        lines.append(
            f"[#{i} job={job} {speaker} {_fmt_time(start)}-{_fmt_time(end)}] {hit.text}"
        )
    return "\n".join(lines)


async def load_history(
    db: AsyncSession, conversation_id: uuid.UUID, limit: int = _MAX_HISTORY
) -> list[DBChatMessage]:
    stmt = (
        select(DBChatMessage)
        .where(DBChatMessage.conversation_id == conversation_id)
        .order_by(DBChatMessage.created_at.desc())
        .limit(limit)
    )
    result = await db.execute(stmt)
    return list(reversed(result.scalars().all()))


def build_messages(
    user_message: str,
    history: list[DBChatMessage],
    context_block: str,
) -> list[ChatMessage]:
    system = (
        SYSTEM_PROMPT
        + "\n\n=== Transcript context ===\n"
        + context_block
        + "\n=== End of context ==="
    )
    msgs: list[ChatMessage] = [ChatMessage(role="system", content=system)]
    for h in history:
        if h.role in ("user", "assistant"):
            msgs.append(ChatMessage(role=h.role, content=h.content))
    msgs.append(ChatMessage(role="user", content=user_message))
    return msgs


def retrieve_context(
    user_id: uuid.UUID, query: str, job_ids: list[str] | None
) -> list[SearchHit]:
    return search(user_id=user_id, query=query, job_ids=job_ids, top_k=_TOP_K)


def llm_stream(
    messages: list[ChatMessage], cfg: ResolvedLLMConfig
) -> Generator[str, None, None]:
    yield from stream_chat(
        messages,
        provider=cfg.provider,
        api_key=cfg.api_key,
        base_url=cfg.base_url,
        model=cfg.model,
        temperature=cfg.temperature,
        max_tokens=cfg.max_tokens,
    )


def llm_complete(messages: list[ChatMessage], cfg: ResolvedLLMConfig) -> str:
    resp = chat(
        messages,
        provider=cfg.provider,
        api_key=cfg.api_key,
        base_url=cfg.base_url,
        model=cfg.model,
        temperature=cfg.temperature,
        max_tokens=cfg.max_tokens,
    )
    return resp.content
