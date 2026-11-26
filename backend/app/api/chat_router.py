"""Chat endpoints (RAG over user's transcriptions) and LLM provider config."""
from __future__ import annotations

import asyncio
import json
import uuid
from typing import Annotated, AsyncGenerator

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sse_starlette.sse import EventSourceResponse

from ..auth.dependencies import CurrentUser, CurrentUserJWT
from ..config import settings
from ..crypto import encrypt_str
from ..database import AsyncSessionLocal, get_db
from ..db_models import ChatConversation
from ..db_models import ChatMessage as DBChatMessage
from ..db_models import LLMConfig
from ..llm_engine import PROVIDERS, test_connection
from ..services import chat_service
from .schemas import (
    ChatMessageOut,
    ChatRequest,
    ConversationOut,
    LLMConfigOut,
    LLMConfigUpdate,
    LLMProvidersOut,
    LLMTestRequest,
)

router = APIRouter(prefix="/api/v1", tags=["chat"])


# ============================================================
# Conversations
# ============================================================


async def _get_or_create_conversation(
    db: AsyncSession,
    user,
    conversation_id: uuid.UUID | None,
    job_ids: list[uuid.UUID] | None,
    seed_title: str,
) -> ChatConversation:
    if conversation_id is not None:
        conv = await db.get(ChatConversation, conversation_id)
        if conv is None or conv.user_id != user.id:
            raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Conversation not found")
        return conv
    conv = ChatConversation(
        user_id=user.id,
        title=(seed_title[:80] if seed_title else None),
        job_ids=[str(j) for j in job_ids] if job_ids else None,
    )
    db.add(conv)
    await db.commit()
    await db.refresh(conv)
    return conv


@router.get("/chat/conversations", response_model=list[ConversationOut])
async def list_conversations(
    user: CurrentUser, db: Annotated[AsyncSession, Depends(get_db)]
) -> list[ChatConversation]:
    stmt = (
        select(ChatConversation)
        .where(ChatConversation.user_id == user.id)
        .order_by(ChatConversation.updated_at.desc())
        .limit(100)
    )
    return list((await db.execute(stmt)).scalars().all())


@router.get(
    "/chat/conversations/{conversation_id}/messages",
    response_model=list[ChatMessageOut],
)
async def list_messages(
    conversation_id: uuid.UUID,
    user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[DBChatMessage]:
    conv = await db.get(ChatConversation, conversation_id)
    if conv is None or conv.user_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Conversation not found")
    stmt = (
        select(DBChatMessage)
        .where(DBChatMessage.conversation_id == conv.id)
        .order_by(DBChatMessage.created_at.asc())
    )
    return list((await db.execute(stmt)).scalars().all())


@router.delete(
    "/chat/conversations/{conversation_id}", status_code=status.HTTP_204_NO_CONTENT
)
async def delete_conversation(
    conversation_id: uuid.UUID,
    user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> None:
    conv = await db.get(ChatConversation, conversation_id)
    if conv is None or conv.user_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Conversation not found")
    await db.execute(delete(DBChatMessage).where(DBChatMessage.conversation_id == conv.id))
    await db.delete(conv)
    await db.commit()


# ============================================================
# Chat (streaming via SSE)
# ============================================================


@router.post("/chat")
async def chat_endpoint(
    body: ChatRequest,
    user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    conv = await _get_or_create_conversation(
        db, user, body.conversation_id, body.job_ids, body.message
    )

    # Persist the user's message immediately.
    user_msg = DBChatMessage(conversation_id=conv.id, role="user", content=body.message)
    db.add(user_msg)
    await db.commit()

    cfg = await chat_service.get_user_llm_config(db, user)
    job_ids = [str(j) for j in body.job_ids] if body.job_ids else None
    hits = await asyncio.to_thread(
        chat_service.retrieve_context, user.id, body.message, job_ids
    )
    history = await chat_service.load_history(db, conv.id)
    # Drop the message we just stored from the history copy passed to the LLM
    # (it's added separately as the final "user" turn).
    history = [h for h in history if h.id != user_msg.id]
    messages = chat_service.build_messages(
        body.message,
        history,
        chat_service.build_context_block(hits),
    )
    context_segments = [
        {
            "text": h.text,
            "job_id": h.metadata.get("job_id"),
            "speaker": h.metadata.get("speaker"),
            "start_time": h.metadata.get("start_time"),
            "end_time": h.metadata.get("end_time"),
            "score": h.score,
        }
        for h in hits
    ]

    if not body.stream:
        content = await asyncio.to_thread(chat_service.llm_complete, messages, cfg)
        assistant = DBChatMessage(
            conversation_id=conv.id,
            role="assistant",
            content=content,
            context_segments=context_segments,
        )
        db.add(assistant)
        await db.commit()
        return {
            "conversation_id": str(conv.id),
            "content": content,
            "context_segments": context_segments,
        }

    async def event_gen() -> AsyncGenerator[dict, None]:
        yield {
            "event": "meta",
            "data": json.dumps(
                {
                    "conversation_id": str(conv.id),
                    "context_segments": context_segments,
                }
            ),
        }
        buffer: list[str] = []
        loop = asyncio.get_running_loop()
        try:
            it = await loop.run_in_executor(
                None, lambda: iter(chat_service.llm_stream(messages, cfg))
            )
            while True:
                try:
                    chunk = await loop.run_in_executor(None, next, it, None)
                except StopIteration:
                    break
                if chunk is None:
                    break
                buffer.append(chunk)
                yield {"event": "token", "data": chunk}
        except Exception as exc:  # noqa: BLE001
            yield {"event": "error", "data": str(exc)[:500]}
        full = "".join(buffer)
        if full:
            async with AsyncSessionLocal() as db2:
                db2.add(
                    DBChatMessage(
                        conversation_id=conv.id,
                        role="assistant",
                        content=full,
                        context_segments=context_segments,
                    )
                )
                await db2.commit()
        yield {"event": "done", "data": "1"}

    return EventSourceResponse(event_gen())


# ============================================================
# LLM provider config
# ============================================================


@router.get("/llm/providers", response_model=LLMProvidersOut)
async def list_llm_providers(
    user: CurrentUserJWT, db: Annotated[AsyncSession, Depends(get_db)]
) -> LLMProvidersOut:
    cfg = (
        await db.execute(select(LLMConfig).where(LLMConfig.user_id == user.id))
    ).scalar_one_or_none()
    active = cfg.provider if cfg else settings.llm_provider
    return LLMProvidersOut(available=list(PROVIDERS.keys()), active=active)


@router.get("/llm/config", response_model=LLMConfigOut)
async def get_llm_config(
    user: CurrentUserJWT, db: Annotated[AsyncSession, Depends(get_db)]
) -> LLMConfigOut:
    cfg = (
        await db.execute(select(LLMConfig).where(LLMConfig.user_id == user.id))
    ).scalar_one_or_none()
    if cfg is None:
        return LLMConfigOut(
            provider=settings.llm_provider,
            base_url=settings.llm_base_url,
            model=settings.llm_model,
            temperature=settings.llm_temperature,
            max_tokens=settings.llm_max_tokens,
            has_api_key=bool(settings.llm_api_key),
        )
    return LLMConfigOut(
        provider=cfg.provider,
        base_url=cfg.base_url,
        model=cfg.model,
        temperature=cfg.temperature,
        max_tokens=cfg.max_tokens,
        has_api_key=bool(cfg.api_key_encrypted),
    )


@router.put("/llm/config", response_model=LLMConfigOut)
async def update_llm_config(
    body: LLMConfigUpdate,
    user: CurrentUserJWT,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> LLMConfigOut:
    cfg = (
        await db.execute(select(LLMConfig).where(LLMConfig.user_id == user.id))
    ).scalar_one_or_none()
    if cfg is None:
        cfg = LLMConfig(user_id=user.id, provider=body.provider, model=body.model)
        db.add(cfg)
    cfg.provider = body.provider
    cfg.model = body.model
    cfg.base_url = body.base_url
    cfg.temperature = body.temperature
    cfg.max_tokens = body.max_tokens
    if body.api_key is not None:
        cfg.api_key_encrypted = encrypt_str(body.api_key) if body.api_key else None
    await db.commit()
    await db.refresh(cfg)
    return LLMConfigOut(
        provider=cfg.provider,
        base_url=cfg.base_url,
        model=cfg.model,
        temperature=cfg.temperature,
        max_tokens=cfg.max_tokens,
        has_api_key=bool(cfg.api_key_encrypted),
    )


@router.post("/llm/test")
async def test_llm(body: LLMTestRequest, user: CurrentUserJWT) -> dict:
    return await asyncio.to_thread(
        test_connection,
        body.provider,
        api_key=body.api_key,
        base_url=body.base_url,
        model=body.model,
    )


# Suppress unused-import warning for func — kept for convenience in future stats queries.
_ = func
