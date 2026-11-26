"""ChromaDB wrapper for transcription segment storage and RAG search.

We supply the embedding vectors explicitly (via embedding_engine.embed) instead of
letting Chroma compute them — this keeps the embedding model swap a one-file change.
"""
from __future__ import annotations

import uuid
from dataclasses import dataclass
from threading import Lock
from typing import Any

import chromadb
from chromadb.config import Settings as ChromaSettings

from ..config import settings
from ..embedding_engine import embed
from ..model_engine import Segment

_COLLECTION = "transcriptions"
_client = None
_collection = None
_lock = Lock()


def _get_collection():
    global _client, _collection
    if _collection is None:
        with _lock:
            if _collection is None:
                _client = chromadb.PersistentClient(
                    path=str(settings.chroma_persist_dir),
                    settings=ChromaSettings(anonymized_telemetry=False, allow_reset=False),
                )
                _collection = _client.get_or_create_collection(
                    _COLLECTION, metadata={"hnsw:space": "cosine"}
                )
    return _collection


@dataclass
class SearchHit:
    text: str
    score: float
    metadata: dict[str, Any]


def index_segments(
    *,
    user_id: uuid.UUID,
    job_id: uuid.UUID,
    segments: list[Segment],
    language: str | None = None,
    source_url: str | None = None,
) -> int:
    if not segments:
        return 0
    coll = _get_collection()
    ids: list[str] = []
    docs: list[str] = []
    metas: list[dict] = []
    for i, seg in enumerate(segments):
        ids.append(f"{job_id}:{i}")
        docs.append(seg.text)
        metas.append(
            {
                "user_id": str(user_id),
                "job_id": str(job_id),
                "speaker": seg.speaker or "",
                "start_time": float(seg.start),
                "end_time": float(seg.end),
                "language": language or "",
                "source_url": source_url or "",
                "segment_index": i,
            }
        )
    vectors = embed(docs)
    coll.upsert(ids=ids, documents=docs, metadatas=metas, embeddings=vectors)
    return len(ids)


def delete_job(job_id: uuid.UUID) -> None:
    coll = _get_collection()
    coll.delete(where={"job_id": str(job_id)})


def _user_filter(user_id: uuid.UUID, job_ids: list[str] | None) -> dict:
    base: dict = {"user_id": str(user_id)}
    if job_ids:
        return {"$and": [base, {"job_id": {"$in": job_ids}}]}
    return base


def search(
    *,
    user_id: uuid.UUID,
    query: str,
    job_ids: list[str] | None = None,
    top_k: int = 10,
) -> list[SearchHit]:
    if not query.strip():
        return []
    coll = _get_collection()
    vec = embed([query])[0]
    res = coll.query(
        query_embeddings=[vec],
        n_results=max(1, min(top_k, 50)),
        where=_user_filter(user_id, job_ids),
        include=["documents", "metadatas", "distances"],
    )
    docs = (res.get("documents") or [[]])[0]
    metas = (res.get("metadatas") or [[]])[0]
    dists = (res.get("distances") or [[]])[0]
    out: list[SearchHit] = []
    for doc, meta, dist in zip(docs, metas, dists, strict=False):
        score = max(0.0, 1.0 - float(dist))  # cosine distance → similarity
        out.append(SearchHit(text=doc, score=score, metadata=dict(meta)))
    return out
