"""
EMBEDDING ENGINE
================
The ONLY file that knows about embedding models. Swap models by editing
`embed()`. Keep the signature stable — the rest of the app depends on it.

Default: sentence-transformers/all-MiniLM-L6-v2 (local, fast, 384 dims).
"""
from __future__ import annotations

import os
from threading import Lock

_MODEL_NAME = os.getenv("EMBEDDING_MODEL", "all-MiniLM-L6-v2")

_model = None
_lock = Lock()


def _get_model():
    global _model
    if _model is None:
        with _lock:
            if _model is None:
                from sentence_transformers import SentenceTransformer

                _model = SentenceTransformer(_MODEL_NAME)
    return _model


def embed(texts: list[str]) -> list[list[float]]:
    """Embed a list of strings. Returns a list of float vectors."""
    if not texts:
        return []
    model = _get_model()
    vectors = model.encode(texts, normalize_embeddings=True, show_progress_bar=False)
    return [v.tolist() for v in vectors]


# ============================================================
# ALTERNATIVE: OpenAI embeddings
# ============================================================
# from openai import OpenAI
# _client = OpenAI()
# def embed(texts: list[str]) -> list[list[float]]:
#     if not texts: return []
#     resp = _client.embeddings.create(model="text-embedding-3-small", input=texts)
#     return [item.embedding for item in resp.data]
