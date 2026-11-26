"""Semantic search across the user's transcriptions via ChromaDB."""
from __future__ import annotations

import uuid

from fastapi import APIRouter

from ..auth.dependencies import CurrentUser
from ..services import vector_store
from .schemas import SearchHitOut, SearchRequest, SearchResponse

router = APIRouter(prefix="/api/v1/search", tags=["search"])


@router.post("", response_model=SearchResponse)
async def semantic_search(body: SearchRequest, user: CurrentUser) -> SearchResponse:
    job_ids = [str(j) for j in body.job_ids] if body.job_ids else None
    hits = vector_store.search(
        user_id=user.id, query=body.query, job_ids=job_ids, top_k=body.top_k
    )
    out: list[SearchHitOut] = []
    for h in hits:
        try:
            jid = uuid.UUID(str(h.metadata.get("job_id", "")))
        except ValueError:
            continue
        out.append(
            SearchHitOut(
                text=h.text,
                score=h.score,
                job_id=jid,
                speaker=(h.metadata.get("speaker") or None),
                start_time=float(h.metadata.get("start_time", 0.0)),
                end_time=float(h.metadata.get("end_time", 0.0)),
            )
        )
    return SearchResponse(hits=out)
