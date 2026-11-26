# TranscribeIt — Full Implementation Prompt

## What We're Building

A self-hosted video/audio transcription service with:
- **Web UI** — Users visit the site, paste any video/audio link (YouTube, Instagram, Reddit, Twitter, Google Drive, Dropbox, direct URLs) OR upload a video/audio file. They get a full transcription with timestamps and speaker diarization.
- **REST API** — Developers get API key access. Same features as the UI — send a URL or upload a file, get transcription back.
- **RAG-ready storage** — All transcriptions are embedded and stored in ChromaDB for future semantic search and retrieval-augmented generation.
- **Chat with AI** — Users can chat with an AI about their transcriptions. Ask questions, get summaries, extract insights. Supports multiple LLM providers (NVIDIA, OpenAI, OpenRouter, LlamaCpp, Ollama).

---

## Core Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│                          FRONTEND (React + Vite + Tailwind)          │
│  • Login/Register          • Paste URL or Upload File               │
│  • Dashboard (history)     • Progress Tracking                      │
│  • Transcript Viewer       • Export (SRT/VTT/TXT/JSON)              │
│  • API Key Management      • Usage Meter                            │
│  • Chat with AI            • LLM Provider Settings                  │
└────────────────────────────────┬────────────────────────────────────┘
                                 │ HTTP
                                 ▼
┌─────────────────────────────────────────────────────────────────────┐
│                     BACKEND (FastAPI + Python 3.11+)                 │
│                                                                     │
│  ┌─────────────┐  ┌──────────────┐  ┌───────────────┐             │
│  │ Auth Layer  │  │ API Router   │  │ Usage Limiter │             │
│  │ (JWT + API  │  │ /api/v1/*    │  │ (5 free /     │             │
│  │  Keys)      │  │              │  │  30 min cap)  │             │
│  └─────────────┘  └──────────────┘  └───────────────┘             │
│                                                                     │
│  ┌─────────────────────────────────────────────────────────┐       │
│  │              TASK QUEUE (Celery + Redis)                  │       │
│  │  • Download media (yt-dlp / httpx)                       │       │
│  │  • Extract audio (FFmpeg → 16kHz mono WAV)               │       │
│  │  • Transcribe (→ model_engine.py)                        │       │
│  │  • Embed + store in ChromaDB                             │       │
│  │  • Update job status                                     │       │
│  └─────────────────────────────────────────────────────────┘       │
│                                                                     │
│  ┌─────────────────────────────────────────────────────────┐       │
│  │              MODEL ENGINE (single file: model_engine.py)  │       │
│  │                                                           │       │
│  │  This is the ONLY file that touches transcription models. │       │
│  │  It contains:                                             │       │
│  │    • A `transcribe()` function                           │       │
│  │    • Model loading / API call logic                      │       │
│  │    • Config for which model to use                       │       │
│  │    • Normalized output (always returns same structure)   │       │
│  │                                                           │       │
│  │  To swap models: edit THIS FILE ONLY.                    │       │
│  │  Examples of what can go here:                           │       │
│  │    • OpenAI Whisper API call                             │       │
│  │    • faster-whisper,large whisper,qwen asr,pyan note speaker diarization like local models using hugging face library                          │       │
│  │    • HuggingFace Inference API                           │       │
│  │    • AssemblyAI / Deepgram API                           │       │
│  │    • Any future model                                    │       │
│  │                                                           │       │
│  │  The rest of the app NEVER imports model libraries.      │       │
│  │  The rest of the app only calls model_engine.transcribe()│       │
│  └─────────────────────────────────────────────────────────┘       │
│                                                                     │
│  ┌─────────────────────────────────────────────────────────┐       │
│  │              LLM ENGINE (single file: llm_engine.py)       │       │
│  │                                                           │       │
│  │  This is the ONLY file that handles LLM chat logic.      │       │
│  │  It contains:                                             │       │
│  │    • A `chat()` function                                 │       │
│  │    • A `stream_chat()` function (for streaming responses)│       │
│  │    • Provider config (NVIDIA, OpenAI, OpenRouter,        │       │
│  │      LlamaCpp, Ollama)                                   │       │
│  │    • Normalized output (always returns same structure)   │       │
│  │                                                           │       │
│  │  To swap LLM providers: edit THIS FILE ONLY.             │       │
│  └─────────────────────────────────────────────────────────┘       │
│                                                                     │
│  ┌─────────────────────────────────────────────────────────┐       │
│  │              EMBEDDING + VECTOR STORE                     │       │
│  │                                                           │       │
│  │  embedding_engine.py — single file for embedding model   │       │
│  │    • Same pattern as model_engine.py                     │       │
│  │    • Currently: sentence-transformers or OpenAI embed    │       │
│  │    • Swappable: edit this one file                       │       │
│  │                                                           │       │
│  │  ChromaDB — vector database                              │       │
│  │    • Stores transcription segments as vectors            │       │
│  │    • Metadata: job_id, user_id, timestamp, speaker       │       │
│  │    • Enables semantic search across all transcriptions   │       │
│  │    • RAG pipeline: query transcriptions with LLM chat    │       │
│  └─────────────────────────────────────────────────────────┘       │
│                                                                     │
│  ┌─────────────────────────────────────────────────────────┐       │
│  │              DATABASE (SQLite → PostgreSQL later)         │       │
│  │                                                           │       │
│  │  SQLAlchemy ORM — swap DB by changing connection string   │       │
│  │  Tables: users, jobs, api_keys, usage_records            │       │
│  └─────────────────────────────────────────────────────────┘       │
└─────────────────────────────────────────────────────────────────────┘
```

---

## Feature 1: Web UI Transcription

### User Flow
1. User registers with email/password → logs in → gets JWT
2. User lands on dashboard showing usage (X/5 transcriptions used, Y/30 min used)
3. User goes to "Transcribe" page
4. User either:
   - **Pastes a URL** (YouTube, Instagram, Reddit, Twitter, Vimeo, Google Drive, Dropbox, any direct video/audio URL)
   - **Uploads a file** (drag-and-drop or file picker — supports mp4, mkv, avi, webm, mov, mp3, wav, flac, ogg, m4a, aac, wma)
5. Optionally selects language (or leaves as "auto-detect")
6. Clicks "Transcribe"
7. Sees real-time progress: Downloading → Extracting Audio → Transcribing → Processing → Done
8. Gets result page with:
   - Full transcript with timestamps per segment
   - Speaker labels (Speaker 1, Speaker 2, etc.) if diarization available
   - Export buttons: SRT, VTT, TXT, JSON
   - Copy to clipboard button
9. Transcription is saved to history (accessible from dashboard)

### Supported URL Types
- **Social/Video platforms** (handled by yt-dlp): YouTube, Instagram Reels, Reddit video, Twitter/X video, TikTok, Vimeo, Facebook, Dailymotion, Twitch clips, and 1000+ more
- **Cloud storage** (handled by custom URL resolvers):
  - Google Drive share links → extract direct download URL
  - Dropbox share links → convert to direct download
  - OneDrive share links → resolve to direct URL
- **Direct URLs**: Any URL ending in a media file extension or serving media content-type

---

## Feature 2: REST API

### Authentication
- User generates API key from dashboard (POST /api/v1/keys)
- API requests include header: `X-API-Key: sk_live_xxxxx`
- Same usage limits apply (shared with web UI usage)

### Endpoints

```
POST /api/v1/transcribe
  Body (JSON): { "url": "https://youtube.com/watch?v=..." }
  OR Body (multipart): file upload
  Optional params: { "language": "en", "diarize": true }
  Response: { "job_id": "uuid", "status": "queued" }

GET /api/v1/jobs/{job_id}
  Response: { "status": "processing|completed|failed", "progress": 75, "result": {...} }

GET /api/v1/jobs/{job_id}/export?format=srt|vtt|txt|json
  Response: file download

GET /api/v1/jobs
  Response: list of user's jobs with pagination

POST /api/v1/search
  Body: { "query": "what did they say about pricing?" }
  Response: relevant transcript segments (RAG search via ChromaDB)

POST /api/v1/chat
  Body: { "message": "Summarize what they discussed about pricing", "job_ids": ["uuid", ...] | null, "conversation_id": "uuid" | null }
  Response (streaming): Server-Sent Events with AI response chunks
  Notes:
    - If job_ids provided → RAG context from those specific transcriptions
    - If job_ids is null → RAG context from ALL user's transcriptions
    - conversation_id enables multi-turn chat (stores history in Redis)

GET /api/v1/chat/conversations
  Response: list of user's chat conversations with pagination

DELETE /api/v1/chat/conversations/{conversation_id}
  Response: deletes conversation history

GET /api/v1/llm/providers
  Response: { "available": ["nvidia", "openai", "openrouter", "llamacpp", "ollama"], "active": "nvidia" }

PUT /api/v1/llm/config
  Body: { "provider": "nvidia", "model": "meta/llama-3.1-8b-instruct", "temperature": 0.7, "max_tokens": 4096 }
  Response: { "status": "ok" }
  Notes: Per-user LLM provider configuration (stored in DB)

GET /api/v1/usage
  Response: { "transcriptions_used": 3, "transcriptions_limit": 5, "minutes_used": 12.5, "minutes_limit": 30 }
```

---

## Feature 3: RAG-Ready Transcription Storage

### How It Works
1. After transcription completes, each segment (text chunk with timestamp) is:
   - Embedded using the embedding model (embedding_engine.py)
   - Stored in ChromaDB with metadata (job_id, user_id, speaker, start_time, end_time)
2. Users can search across ALL their transcriptions semantically:
   - "What did they discuss about the budget?" → returns relevant segments from any transcription
3. The Chat with AI feature uses this data for RAG-powered Q&A over transcriptions

### ChromaDB Schema
```python
collection: "transcriptions"
document: segment text
metadata: {
    "user_id": "uuid",
    "job_id": "uuid",
    "speaker": "Speaker 1",
    "start_time": 45.2,
    "end_time": 52.8,
    "language": "en",
    "source_url": "https://...",
    "created_at": "2026-05-31T..."
}
embedding: vector from embedding_engine
```

---

## Feature 4: Chat with AI

### Overview
Users can chat with an AI about their transcriptions. The system retrieves relevant transcript segments from ChromaDB (RAG) and sends them as context to the LLM. Supports multiple providers via OpenAI-compatible API format.

### Supported LLM Providers

| Provider | Type | Base URL | Notes |
|----------|------|----------|-------|
| **NVIDIA** | Cloud API | `https://integrate.api.nvidia.com/v1` | NIM endpoints, fast inference |
| **OpenAI** | Cloud API | `https://api.openai.com/v1` | GPT-4o, GPT-4o-mini, etc. |
| **OpenRouter** | Cloud API | `https://openrouter.ai/api/v1` | Access 100+ models via one API |
| **Ollama** | Local | `http://localhost:11434/v1` | Run open-source models locally |
| **LlamaCpp** | Local | `http://localhost:8080/v1` | llama.cpp server, GGUF models |

All providers use the **OpenAI-compatible chat completions API format**, making them interchangeable by just changing the base_url, api_key, and model name.

### User Flow (Web UI)
1. User navigates to "Chat" page
2. User optionally selects which transcription(s) to chat about (or "All")
3. User types a question: "What were the key takeaways from this meeting?"
4. System:
   - Embeds the question using embedding_engine.embed()
   - Queries ChromaDB for relevant transcript segments (filtered by user + selected jobs)
   - Constructs a prompt with the retrieved context + user question + conversation history
   - Streams the LLM response back via Server-Sent Events
5. Response appears in real-time with token-by-token streaming
6. Conversation history is preserved for multi-turn follow-ups

### User Flow (LLM Settings)
1. User goes to "Settings > LLM Provider"
2. User selects provider from dropdown (NVIDIA, OpenAI, OpenRouter, Ollama, LlamaCpp)
3. User enters:
   - API Key (for cloud providers)
   - Base URL (auto-filled based on provider, editable)
   - Model name (e.g., `meta/llama-3.1-8b-instruct`)
   - Temperature (0.0 - 2.0, default 0.7)
   - Max tokens (default 4096)
4. User clicks "Test Connection" → backend makes a quick test call
5. User clicks "Save" → config stored in DB (API key encrypted)

### RAG Chat Pipeline
```
1. User sends message
2. Embed message → query ChromaDB for top-K relevant segments (K=10)
3. Build system prompt:
   "You are a helpful assistant that answers questions about transcriptions.
    Use the following transcript excerpts as context:
    [segment 1: Speaker 1 @ 0:45-0:52: "..."]
    [segment 2: Speaker 2 @ 1:30-1:38: "..."]
    ...
    Answer based on the context. Cite timestamps when relevant.
    If the context doesn't contain the answer, say so."
4. Include conversation history (last N messages)
5. Send to LLM via llm_engine.stream_chat()
6. Stream response tokens back to user via SSE
7. Save message + response to ChatMessage table
```

---

## The Model Engine (model_engine.py) — KEY DESIGN

This is a SINGLE Python file. It is the ONLY place in the entire application that knows about transcription models. The rest of the app just calls `transcribe(audio_path)` and gets back a standardized result.

### Design Principles
- **One file, one function**: `transcribe(audio_path: str, language: str | None = None) -> TranscriptionResult`
- **Swap models by editing this file**: Change the imports, change the API call or model loading, done.
- **No abstraction layers, no factories, no inheritance** — just a function that takes audio in and gives transcription out.
- **Normalized output**: No matter what model is inside, the output is always the same `TranscriptionResult` dataclass.
- **All model-specific code is contained HERE**: API keys, model loading, chunking logic, prompt formatting — everything model-related stays in this one file.

### Example: model_engine.py with OpenAI Whisper API

```python
"""
MODEL ENGINE — Transcription
============================
This is the ONLY file that handles transcription model logic.
To switch models: replace the implementation inside transcribe().
The rest of the application only calls transcribe() and expects TranscriptionResult back.

Current model: OpenAI Whisper API
To switch to local whisper: comment out OpenAI section, uncomment local section.
To switch to AssemblyAI: replace with AssemblyAI API call.
"""

import os
from dataclasses import dataclass, field
from openai import OpenAI

# ============================================================
# OUTPUT FORMAT (DO NOT CHANGE — the rest of the app depends on this)
# ============================================================

@dataclass
class Segment:
    text: str
    start: float  # seconds
    end: float    # seconds
    speaker: str | None = None  # "Speaker 1", "Speaker 2", etc.
    confidence: float | None = None

@dataclass
class TranscriptionResult:
    segments: list[Segment] = field(default_factory=list)
    full_text: str = ""
    language: str = ""
    duration_seconds: float = 0.0

# ============================================================
# MODEL IMPLEMENTATION (EDIT THIS SECTION TO SWAP MODELS)
# ============================================================

# --- Currently using: OpenAI Whisper API ---

client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

def transcribe(audio_path: str, language: str | None = None) -> TranscriptionResult:
    """
    Transcribe an audio file. Returns TranscriptionResult.
    
    To swap models, replace the body of this function.
    Keep the signature and return type the same.
    """
    with open(audio_path, "rb") as audio_file:
        response = client.audio.transcriptions.create(
            model="whisper-1",
            file=audio_file,
            response_format="verbose_json",
            timestamp_granularities=["segment"],
            language=language,
        )
    
    segments = []
    for seg in response.segments:
        segments.append(Segment(
            text=seg.text.strip(),
            start=seg.start,
            end=seg.end,
            speaker=None,  # OpenAI API doesn't do diarization
            confidence=seg.avg_logprob if hasattr(seg, 'avg_logprob') else None,
        ))
    
    return TranscriptionResult(
        segments=segments,
        full_text=response.text,
        language=response.language,
        duration_seconds=response.duration,
    )


# --- ALTERNATIVE: Local faster-whisper (uncomment to use) ---
#
# from faster_whisper import WhisperModel
#
# model = WhisperModel("base", device="cpu", compute_type="int8")
#
# def transcribe(audio_path: str, language: str | None = None) -> TranscriptionResult:
#     segments_gen, info = model.transcribe(audio_path, language=language, beam_size=5)
#     segments = []
#     full_text_parts = []
#     for seg in segments_gen:
#         segments.append(Segment(
#             text=seg.text.strip(),
#             start=seg.start,
#             end=seg.end,
#             speaker=None,
#             confidence=seg.avg_logprob,
#         ))
#         full_text_parts.append(seg.text.strip())
#     return TranscriptionResult(
#         segments=segments,
#         full_text=" ".join(full_text_parts),
#         language=info.language,
#         duration_seconds=info.duration,
#     )


# --- ALTERNATIVE: HuggingFace Inference API (uncomment to use) ---
#
# import requests
#
# HF_TOKEN = os.getenv("HF_API_TOKEN")
# HF_MODEL = "openai/whisper-large-v3"
# API_URL = f"https://api-inference.huggingface.co/models/{HF_MODEL}"
#
# def transcribe(audio_path: str, language: str | None = None) -> TranscriptionResult:
#     with open(audio_path, "rb") as f:
#         data = f.read()
#     headers = {"Authorization": f"Bearer {HF_TOKEN}"}
#     response = requests.post(API_URL, headers=headers, data=data)
#     result = response.json()
#     # Parse HF response into TranscriptionResult...
#     ...
```

### Example: embedding_engine.py (same pattern)

```python
"""
EMBEDDING ENGINE
================
This is the ONLY file that handles embedding model logic.
To switch embedding models: replace the implementation inside embed().

Current model: sentence-transformers/all-MiniLM-L6-v2 (local)
"""

from sentence_transformers import SentenceTransformer

model = SentenceTransformer("all-MiniLM-L6-v2")

def embed(texts: list[str]) -> list[list[float]]:
    """
    Embed a list of text strings. Returns list of vectors.
    To swap models, replace the body of this function.
    """
    embeddings = model.encode(texts, normalize_embeddings=True)
    return embeddings.tolist()


# --- ALTERNATIVE: OpenAI Embeddings API ---
#
# from openai import OpenAI
# client = OpenAI()
#
# def embed(texts: list[str]) -> list[list[float]]:
#     response = client.embeddings.create(model="text-embedding-3-small", input=texts)
#     return [item.embedding for item in response.data]
```

### Example: llm_engine.py (same single-file pattern)

```python
"""
LLM ENGINE — Chat with AI
==========================
This is the ONLY file that handles LLM chat logic.
To switch providers: change the config variables or edit this file.
The rest of the application only calls chat() / stream_chat() and expects ChatResponse back.

Supported providers (all use OpenAI-compatible API format):
  - NVIDIA NIM (https://integrate.api.nvidia.com/v1)
  - OpenAI (https://api.openai.com/v1)
  - OpenRouter (https://openrouter.ai/api/v1)
  - Ollama (http://localhost:11434/v1)
  - LlamaCpp (http://localhost:8080/v1)

Current default: NVIDIA (meta/llama-3.1-8b-instruct)
"""

import os
from dataclasses import dataclass, field
from typing import Generator
from openai import OpenAI

# ============================================================
# OUTPUT FORMAT (DO NOT CHANGE — the rest of the app depends on this)
# ============================================================

@dataclass
class ChatMessage:
    role: str  # "system" | "user" | "assistant"
    content: str

@dataclass
class ChatResponse:
    content: str
    model: str
    provider: str
    usage: dict = field(default_factory=dict)  # {"prompt_tokens": X, "completion_tokens": Y}

# ============================================================
# PROVIDER CONFIGURATION
# ============================================================

PROVIDERS = {
    "nvidia": {
        "base_url": "https://integrate.api.nvidia.com/v1",
        "default_model": "meta/llama-3.1-8b-instruct",
    },
    "openai": {
        "base_url": "https://api.openai.com/v1",
        "default_model": "gpt-4o-mini",
    },
    "openrouter": {
        "base_url": "https://openrouter.ai/api/v1",
        "default_model": "meta-llama/llama-3.1-8b-instruct",
    },
    "ollama": {
        "base_url": "http://localhost:11434/v1",
        "default_model": "llama3.1",
    },
    "llamacpp": {
        "base_url": "http://localhost:8080/v1",
        "default_model": "default",
    },
}

# ============================================================
# LLM IMPLEMENTATION (EDIT THIS SECTION TO SWAP DEFAULTS)
# ============================================================

# Default config from environment (can be overridden per-user from DB)
DEFAULT_PROVIDER = os.getenv("LLM_PROVIDER", "nvidia")
DEFAULT_API_KEY = os.getenv("LLM_API_KEY", "")
DEFAULT_BASE_URL = os.getenv("LLM_BASE_URL", PROVIDERS[DEFAULT_PROVIDER]["base_url"])
DEFAULT_MODEL = os.getenv("LLM_MODEL", PROVIDERS[DEFAULT_PROVIDER]["default_model"])
DEFAULT_TEMPERATURE = float(os.getenv("LLM_TEMPERATURE", "0.7"))
DEFAULT_MAX_TOKENS = int(os.getenv("LLM_MAX_TOKENS", "4096"))


def _get_client(
    provider: str | None = None,
    api_key: str | None = None,
    base_url: str | None = None,
) -> OpenAI:
    """Create an OpenAI-compatible client for any provider."""
    provider = provider or DEFAULT_PROVIDER
    base_url = base_url or PROVIDERS.get(provider, {}).get("base_url", DEFAULT_BASE_URL)
    api_key = api_key or DEFAULT_API_KEY

    # Local providers (Ollama, LlamaCpp) don't need a real API key
    if provider in ("ollama", "llamacpp") and not api_key:
        api_key = "not-needed"

    return OpenAI(api_key=api_key, base_url=base_url)


def chat(
    messages: list[ChatMessage],
    model: str | None = None,
    provider: str | None = None,
    api_key: str | None = None,
    base_url: str | None = None,
    temperature: float | None = None,
    max_tokens: int | None = None,
) -> ChatResponse:
    """
    Send messages to LLM and get a complete response.

    To swap providers, change the parameters or environment variables.
    Keep the signature and return type the same.
    """
    client = _get_client(provider, api_key, base_url)
    model = model or DEFAULT_MODEL
    temperature = temperature if temperature is not None else DEFAULT_TEMPERATURE
    max_tokens = max_tokens or DEFAULT_MAX_TOKENS

    response = client.chat.completions.create(
        model=model,
        messages=[{"role": m.role, "content": m.content} for m in messages],
        temperature=temperature,
        max_tokens=max_tokens,
        stream=False,
    )

    return ChatResponse(
        content=response.choices[0].message.content,
        model=response.model,
        provider=provider or DEFAULT_PROVIDER,
        usage={
            "prompt_tokens": response.usage.prompt_tokens if response.usage else 0,
            "completion_tokens": response.usage.completion_tokens if response.usage else 0,
        },
    )


def stream_chat(
    messages: list[ChatMessage],
    model: str | None = None,
    provider: str | None = None,
    api_key: str | None = None,
    base_url: str | None = None,
    temperature: float | None = None,
    max_tokens: int | None = None,
) -> Generator[str, None, None]:
    """
    Send messages to LLM and stream response tokens.
    Yields content strings as they arrive.

    Usage:
        for chunk in stream_chat(messages):
            send_sse_event(chunk)
    """
    client = _get_client(provider, api_key, base_url)
    model = model or DEFAULT_MODEL
    temperature = temperature if temperature is not None else DEFAULT_TEMPERATURE
    max_tokens = max_tokens or DEFAULT_MAX_TOKENS

    stream = client.chat.completions.create(
        model=model,
        messages=[{"role": m.role, "content": m.content} for m in messages],
        temperature=temperature,
        max_tokens=max_tokens,
        stream=True,
    )

    for chunk in stream:
        if chunk.choices and chunk.choices[0].delta.content:
            yield chunk.choices[0].delta.content


def test_connection(
    provider: str,
    api_key: str | None = None,
    base_url: str | None = None,
    model: str | None = None,
) -> dict:
    """
    Test if a provider configuration works.
    Returns {"ok": True} or {"ok": False, "error": "..."}.
    """
    try:
        result = chat(
            messages=[ChatMessage(role="user", content="Say 'hello' in one word.")],
            model=model,
            provider=provider,
            api_key=api_key,
            base_url=base_url,
            max_tokens=10,
        )
        return {"ok": True, "model": result.model}
    except Exception as e:
        return {"ok": False, "error": str(e)}
```

---

## Pricing / Usage Model

### Free Tier (on signup)
- **5 transcriptions** total
- **30 minutes** total audio duration
- Whichever limit is hit first blocks further usage
- Applies to BOTH web UI and API usage (same account, shared quota)

### Enforcement
- Before every transcription job starts, server checks:
  1. `user.transcription_count < 5`
  2. `user.total_minutes_used < 30`
- If either fails → return 403 with `{"error": "quota_exceeded", "message": "..."}`
- After job completes → increment counters in DB

### Future Paid Tiers (Stripe — not built now, but schema-ready)
- `User.tier` field: "free" | "pro" | "enterprise"
- `User.stripe_customer_id` field: nullable, for future integration
- Tier limits stored in config, not hardcoded

---

## Tech Stack Summary

| Component | Technology | Notes |
|-----------|-----------|-------|
| Backend Framework | **FastAPI** | Python 3.11+, async |
| Database | **SQLite** (now) → **PostgreSQL** (later) | Via SQLAlchemy, swap = change connection string |
| ORM | **SQLAlchemy** (async) | Models work with both SQLite and PostgreSQL |
| Vector DB | **ChromaDB** | Local persistent storage, stores transcription embeddings |
| Embedding Model | **sentence-transformers** (local) OR **OpenAI** | In `embedding_engine.py`, swappable |
| Transcription Model | **Any** (OpenAI API / local whisper / HF / etc.) | In `model_engine.py`, swappable |
| LLM Chat Engine | **OpenAI-compatible** (NVIDIA / OpenAI / OpenRouter / Ollama / LlamaCpp) | In `llm_engine.py`, swappable |
| Task Queue | **Celery + Redis** | Handles async transcription jobs |
| Media Download | **yt-dlp** | YouTube, Instagram, Reddit, Twitter, 1000+ sites |
| Audio Processing | **FFmpeg** | Extract audio from any video format |
| Auth (Web) | **JWT** (access + refresh tokens) | Email/password registration |
| Auth (API) | **API Keys** | `X-API-Key` header |
| Password Hashing | **bcrypt** | Via passlib |
| Frontend | **React 19 + Vite + TypeScript + Tailwind** | SPA |
| Containerization | **Docker + docker-compose** | Redis, app, worker |

---

## Project Structure

```
transcribe-it/
├── backend/
│   ├── pyproject.toml                 # Dependencies
│   ├── .env.example                   # All config variables
│   ├── alembic.ini                    # DB migration config
│   ├── alembic/                       # Migration scripts
│   │
│   ├── app/
│   │   ├── main.py                    # FastAPI app, CORS, lifespan, mount routers
│   │   ├── config.py                  # Settings from .env (pydantic-settings)
│   │   ├── database.py                # SQLAlchemy engine + session (SQLite/PostgreSQL)
│   │   │
│   │   ├── model_engine.py           # ⭐ THE transcription model file
│   │   ├── embedding_engine.py       # ⭐ THE embedding model file
│   │   ├── llm_engine.py             # ⭐ THE LLM chat engine file (NVIDIA/OpenAI/OpenRouter/LlamaCpp/Ollama)
│   │   │
│   │   ├── auth/
│   │   │   ├── router.py             # POST /auth/register, /auth/login, /auth/refresh
│   │   │   ├── schemas.py            # Pydantic models for auth
│   │   │   ├── dependencies.py       # get_current_user (JWT), verify_api_key
│   │   │   └── utils.py              # JWT creation, password hashing
│   │   │
│   │   ├── api/
│   │   │   ├── router.py             # POST /transcribe, GET /jobs, GET /jobs/{id}
│   │   │   ├── schemas.py            # Request/response Pydantic models
│   │   │   ├── keys_router.py        # API key CRUD
│   │   │   ├── search_router.py      # POST /search (RAG query against ChromaDB)
│   │   │   └── chat_router.py        # POST /chat, GET /conversations, LLM config
│   │   │
│   │   ├── services/
│   │   │   ├── downloader.py         # yt-dlp + GDrive/Dropbox URL resolver
│   │   │   ├── audio.py              # FFmpeg: video → 16kHz mono WAV
│   │   │   ├── subtitles.py          # Generate SRT/VTT/TXT from segments
│   │   │   ├── usage.py              # Check & update user quota
│   │   │   ├── vector_store.py       # ChromaDB operations (store, search)
│   │   │   └── chat_service.py       # Chat orchestration: RAG context retrieval + LLM call
│   │   │
│   │   ├── db_models/
│   │   │   ├── user.py               # User table (email, password_hash, tier, usage)
│   │   │   ├── job.py                # Job table (status, result JSON, duration)
│   │   │   ├── api_key.py            # API key table (key_hash, user_id, active)
│   │   │   ├── usage.py              # Usage record table (per-transcription log)
│   │   │   └── llm_config.py         # Per-user LLM provider config table
│   │   │
│   │   └── worker/
│   │       ├── celery_app.py          # Celery configuration
│   │       └── tasks.py              # transcribe_task(): download → extract → transcribe → embed → store
│   │
│   └── Dockerfile
│
├── frontend/
│   ├── package.json
│   ├── vite.config.ts
│   ├── tailwind.config.js
│   ├── src/
│   │   ├── App.tsx                    # Router setup
│   │   ├── api/client.ts             # Axios/fetch wrapper
│   │   ├── pages/
│   │   │   ├── Login.tsx
│   │   │   ├── Register.tsx
│   │   │   ├── Dashboard.tsx          # Job history + usage meter
│   │   │   ├── Transcribe.tsx         # URL paste + file upload
│   │   │   ├── JobProgress.tsx        # Real-time progress polling
│   │   │   ├── JobResult.tsx          # Transcript viewer + export
│   │   │   ├── Search.tsx             # Semantic search across transcriptions
│   │   │   ├── Chat.tsx               # Chat with AI about transcriptions
│   │   │   ├── LLMSettings.tsx        # Configure LLM provider/model
│   │   │   └── APIKeys.tsx            # Generate/manage API keys
│   │   └── components/
│   │       ├── UploadZone.tsx         # Drag-and-drop + URL input
│   │       ├── TranscriptViewer.tsx   # Timestamped segments with speakers
│   │       ├── ProgressBar.tsx
│   │       ├── UsageMeter.tsx         # Visual quota usage
│   │       ├── ExportButtons.tsx      # SRT/VTT/TXT/JSON download
│   │       ├── ChatWindow.tsx         # Chat UI with streaming responses
│   │       ├── ChatMessage.tsx        # Individual chat message bubble
│   │       └── LLMProviderForm.tsx    # Provider selection + config form
│   └── Dockerfile
│
├── docker-compose.yml                 # Redis + backend + worker + frontend
├── .gitignore
└── README.md
```

---

## Database Schema (SQLAlchemy — works with SQLite AND PostgreSQL)

```python
# User
class User:
    id: UUID (primary key)
    email: str (unique, indexed)
    password_hash: str
    tier: str = "free"  # "free" | "pro" | "enterprise"
    transcription_count: int = 0
    total_minutes_used: float = 0.0
    stripe_customer_id: str | None = None  # future
    created_at: datetime
    is_active: bool = True

# Job
class Job:
    id: UUID (primary key)
    user_id: UUID (foreign key → User)
    status: str  # "queued" | "downloading" | "extracting" | "transcribing" | "embedding" | "completed" | "failed"
    source_type: str  # "url" | "upload"
    source_url: str | None
    original_filename: str | None
    language: str | None  # user-specified or auto-detected
    duration_seconds: float | None
    result_json: JSON | None  # full TranscriptionResult as JSON
    error_message: str | None
    created_at: datetime
    completed_at: datetime | None

# APIKey
class APIKey:
    id: UUID (primary key)
    user_id: UUID (foreign key → User)
    key_prefix: str  # "sk_live_abc..." (first 8 chars for display)
    key_hash: str  # bcrypt hash of full key
    name: str  # user-given name like "My App"
    is_active: bool = True
    created_at: datetime
    last_used_at: datetime | None

# UsageRecord (audit log)
class UsageRecord:
    id: UUID (primary key)
    user_id: UUID (foreign key → User)
    job_id: UUID (foreign key → Job)
    minutes_used: float
    source: str  # "web" | "api"
    created_at: datetime

# LLMConfig (per-user LLM provider settings)
class LLMConfig:
    id: UUID (primary key)
    user_id: UUID (foreign key → User, unique)  # one config per user
    provider: str  # "nvidia" | "openai" | "openrouter" | "llamacpp" | "ollama"
    api_key_encrypted: str | None  # encrypted with app SECRET_KEY (null for local providers)
    base_url: str | None  # custom endpoint URL
    model: str  # e.g. "meta/llama-3.1-8b-instruct"
    temperature: float = 0.7
    max_tokens: int = 4096
    updated_at: datetime

# ChatConversation
class ChatConversation:
    id: UUID (primary key)
    user_id: UUID (foreign key → User)
    title: str | None  # auto-generated from first message
    job_ids: JSON | None  # list of job UUIDs this chat is scoped to (null = all)
    created_at: datetime
    updated_at: datetime

# ChatMessage
class ChatMessage:
    id: UUID (primary key)
    conversation_id: UUID (foreign key → ChatConversation)
    role: str  # "user" | "assistant"
    content: str
    context_segments: JSON | None  # RAG segments used for this response
    created_at: datetime
```

---

## Transcription Pipeline (worker/tasks.py)

```
Step 1: DOWNLOAD
  - If URL → detect type:
    - YouTube/Instagram/Reddit/Twitter/TikTok → yt-dlp
    - Google Drive → extract file ID, build direct download URL
    - Dropbox → replace dl=0 with dl=1
    - Direct URL → httpx download
  - If file upload → already on disk
  - Validate: file exists, reasonable size (< 2GB)

Step 2: EXTRACT AUDIO
  - FFmpeg: input video/audio → output 16kHz mono WAV
  - Get duration from FFmpeg metadata
  - Check duration against user's remaining quota

Step 3: TRANSCRIBE
  - Call model_engine.transcribe(audio_path, language)
  - Returns TranscriptionResult with segments, full_text, language, duration

Step 4: EMBED + STORE
  - Split transcript into segments (already have them from step 3)
  - Call embedding_engine.embed([seg.text for seg in segments])
  - Store in ChromaDB with metadata (user_id, job_id, timestamps, speaker)

Step 5: SAVE RESULT
  - Store TranscriptionResult as JSON in Job.result_json
  - Update Job.status = "completed"
  - Update User.transcription_count += 1
  - Update User.total_minutes_used += duration_minutes
  - Create UsageRecord entry

Step 6: CLEANUP
  - Delete temporary audio/video files from disk
```

---

## Environment Variables (.env)

```bash
# App
SECRET_KEY=your-jwt-secret-key
DATABASE_URL=sqlite:///./transcribe.db  # Change to postgresql://... later
REDIS_URL=redis://localhost:6379/0
UPLOAD_DIR=./uploads
MAX_UPLOAD_SIZE_MB=2048

# Transcription Model (used in model_engine.py)
OPENAI_API_KEY=sk-...          # If using OpenAI Whisper API
HF_API_TOKEN=hf_...            # If using HuggingFace Inference API
WHISPER_MODEL_SIZE=base        # If using local whisper: tiny/base/small/medium/large-v3

# Embedding Model (used in embedding_engine.py)
EMBEDDING_MODEL=all-MiniLM-L6-v2  # Local sentence-transformers model
# OPENAI_API_KEY=sk-...         # If using OpenAI embeddings instead

# LLM Chat Engine (used in llm_engine.py — default provider, users can override per-account)
LLM_PROVIDER=nvidia              # nvidia | openai | openrouter | llamacpp | ollama
LLM_API_KEY=nvapi-xxxxx          # API key for the LLM provider
LLM_BASE_URL=https://integrate.api.nvidia.com/v1  # Provider base URL
LLM_MODEL=meta/llama-3.1-8b-instruct  # Model identifier
LLM_TEMPERATURE=0.7
LLM_MAX_TOKENS=4096
# For Ollama (local): LLM_BASE_URL=http://localhost:11434/v1, no API key needed
# For LlamaCpp (local): LLM_BASE_URL=http://localhost:8080/v1, no API key needed
# For OpenRouter: LLM_BASE_URL=https://openrouter.ai/api/v1

# ChromaDB
CHROMA_PERSIST_DIR=./chroma_data

# Usage Limits
FREE_TIER_MAX_TRANSCRIPTIONS=5
FREE_TIER_MAX_MINUTES=30

# Future: Stripe
# STRIPE_SECRET_KEY=sk_live_...
# STRIPE_WEBHOOK_SECRET=whsec_...
```

---

## Key Design Decisions

1. **model_engine.py is ONE file, not a factory pattern** — You open it, you see the code, you change the model. No inheritance, no abstract classes, no plugin systems. Just a function. The rest of the app imports `from app.model_engine import transcribe` and never thinks about models.

2. **embedding_engine.py follows the same pattern** — One file, one `embed()` function. Swap the model by editing the file.

3. **ChromaDB for RAG** — Every transcription is embedded and stored. Users can semantically search across all their transcriptions. The Chat with AI feature uses this for context-aware Q&A.

4. **SQLite now, PostgreSQL later** — SQLAlchemy makes this a connection string swap. Same models, same queries.

5. **Celery+Redis for async** — Transcription takes seconds to minutes. Users get a job_id immediately, poll for progress.

6. **Dual auth** — Web UI users get JWT (httpOnly cookies). API users get API keys (X-API-Key header). Both share the same user account and quota.

7. **Usage quota enforced server-side** — Checked before job starts AND after job completes (in case audio was longer than expected).

8. **llm_engine.py follows the same single-file pattern** — One file, one `chat()` function, one `stream_chat()` function. Supports multiple providers (NVIDIA, OpenAI, OpenRouter, LlamaCpp, Ollama) via OpenAI-compatible API format. Users configure their preferred provider per-account.

---

## Supported Input Formats

### Video
mp4, mkv, avi, webm, mov, flv, wmv, m4v, 3gp, ogv, ts

### Audio
mp3, wav, flac, ogg, m4a, aac, wma, opus, amr, aiff

### URL Sources
YouTube, Instagram, Reddit, Twitter/X, TikTok, Vimeo, Facebook, Twitch, Dailymotion, Google Drive, Dropbox, OneDrive, any direct file URL

---

## Verification Checklist

- [ ] Register → login → JWT works
- [ ] Paste YouTube URL → transcription completes with timestamps
- [ ] Paste Google Drive link → download + transcription works
- [ ] Upload .mp4, .mp3, .wav → all transcribed correctly
- [ ] Edit model_engine.py to use different model → app works without other changes
- [ ] Hit 5 transcription limit → get 403 quota exceeded
- [ ] Hit 30 min limit → get 403 quota exceeded
- [ ] Generate API key → call POST /api/v1/transcribe with key → works
- [ ] Export SRT → valid subtitle file with correct timestamps
- [ ] Search across transcriptions → ChromaDB returns relevant segments
- [ ] Chat with AI about a transcription → get relevant answer with cited segments
- [ ] Switch LLM provider (NVIDIA → Ollama) → chat still works
- [ ] Stream chat response → tokens appear in real-time in UI
- [ ] Multi-turn conversation → AI remembers context from previous messages
- [ ] Switch DATABASE_URL to postgresql:// → app works without code changes
- [ ] Edit embedding_engine.py → embeddings still stored correctly
- [ ] Edit llm_engine.py to use different provider → chat works without other changes
