# TranscribeIt — Setup & Usage Guide

A complete guide to install, run, and use the TranscribeIt backend locally.

---

## Table of Contents

1. [Prerequisites](#1-prerequisites)
2. [Backend Installation (Step by Step)](#2-backend-installation)
3. [Environment Variables](#3-environment-variables)
4. [Running the Backend](#4-running-the-backend)
5. [Using Hugging Face Models Locally](#5-using-hugging-face-models-locally)
6. [Using the API with API Keys](#6-using-the-api-with-api-keys)
7. [Docker Setup (One-Command)](#7-docker-setup)
8. [Troubleshooting](#8-troubleshooting)

---

## 1. Prerequisites

Install these on your computer before anything else:

| Tool | Why you need it | How to install |
|------|----------------|----------------|
| **Python 3.11+** | Runs the backend | [python.org/downloads](https://www.python.org/downloads/) |
| **FFmpeg** | Converts audio/video files | `winget install ffmpeg` (Windows) or `brew install ffmpeg` (Mac) |
| **Redis** | Task queue for transcription jobs | [redis.io/downloads](https://redis.io/downloads/) or use Docker |
| **Git** | Clone the repo | [git-scm.com](https://git-scm.com/) |

> **Windows tip**: The easiest way to get Redis on Windows is via Docker:
> ```
> docker run -d --name redis -p 6379:6379 redis:7-alpine
> ```

---

## 2. Backend Installation

Open a terminal and follow these steps one by one:

```bash
# Step 1: Go to the backend folder
cd transcribe-it/backend

# Step 2: Create a virtual environment (keeps your system Python clean)
python -m venv venv

# Step 3: Activate it
# Windows:
venv\Scripts\activate
# Mac/Linux:
source venv/bin/activate

# Step 4: Install all dependencies
pip install -e .

# Step 5: Verify it worked (should print help text)
python -m uvicorn app.main:app --help
```

If step 4 fails, try:
```bash
pip install --upgrade pip
pip install -e .
```

---

## 3. Environment Variables

Create a file called `.env` inside the `backend/` folder:

```bash
# backend/.env

# === REQUIRED (generate random strings, at least 32 characters) ===
SECRET_KEY=change-me-to-a-random-32-char-string-here
ENCRYPTION_KEY=another-random-32-char-string-here-too

# === Database (SQLite works out of the box, no setup needed) ===
DATABASE_URL=sqlite+aiosqlite:///./data/transcribeit.db

# === Redis (make sure Redis is running on this address) ===
REDIS_URL=redis://localhost:6379/0
CELERY_BROKER_URL=redis://localhost:6379/1
CELERY_RESULT_BACKEND=redis://localhost:6379/2

# === Whisper Model (speech-to-text) ===
WHISPER_MODEL_SIZE=base
WHISPER_DEVICE=cpu
WHISPER_COMPUTE_TYPE=int8

# === Optional: Skip Redis entirely for simple local testing ===
# Uncomment the next line to run transcriptions directly (no Redis needed)
# CELERY_TASK_ALWAYS_EAGER=true
```

### Quick explanation of each setting:

| Variable | What it does | Example values |
|----------|-------------|----------------|
| `SECRET_KEY` | Signs authentication tokens | Any random long string |
| `ENCRYPTION_KEY` | Encrypts sensitive data in DB | Any random long string |
| `DATABASE_URL` | Where to store data | `sqlite+aiosqlite:///./data/transcribeit.db` |
| `WHISPER_MODEL_SIZE` | Accuracy vs speed tradeoff | `tiny`, `base`, `small`, `medium`, `large-v3` |
| `WHISPER_DEVICE` | CPU or GPU | `cpu`, `cuda` (if you have NVIDIA GPU) |
| `CELERY_TASK_ALWAYS_EAGER` | Skip Redis (for testing) | `true` or `false` |

### Generate random keys (run in Python):
```python
import secrets
print(secrets.token_urlsafe(48))
```

---

## 4. Running the Backend

You need **3 terminals** (or 2 if using `CELERY_TASK_ALWAYS_EAGER=true`):

### Terminal 1 — Redis (skip if using Docker or CELERY_TASK_ALWAYS_EAGER=true)
```bash
redis-server
```

### Terminal 2 — API Server
```bash
cd transcribe-it/backend
venv\Scripts\activate        # (Windows) or: source venv/bin/activate
uvicorn app.main:app --reload --port 8000
```

You should see:
```
INFO:     Uvicorn running on http://127.0.0.1:8000 (Press CTRL+C to quit)
```

### Terminal 3 — Celery Worker (skip if CELERY_TASK_ALWAYS_EAGER=true)
```bash
cd transcribe-it/backend
venv\Scripts\activate
celery -A app.worker.celery_app:celery_app worker --loglevel=info --concurrency=2
```

### Verify it's working:
Open your browser and go to: **http://localhost:8000/health**

You should see:
```json
{"status": "ok"}
```

### API Documentation:
Open **http://localhost:8000/docs** to see the interactive Swagger UI with all endpoints.

---

## 5. Using Hugging Face Models Locally

The default engine uses **faster-whisper** (a fast implementation of OpenAI's Whisper).
If you want to use Hugging Face's `transformers` library with their ASR models instead, here's how:

### Step 1: Install the Hugging Face libraries

```bash
pip install transformers torch torchaudio
```

> **Note**: If you have an NVIDIA GPU, install the CUDA version of PyTorch:
> ```bash
> pip install torch torchaudio --index-url https://download.pytorch.org/whl/cu121
> ```

### Step 2: Replace the model engine

Open the file `backend/app/model_engine.py` and replace the **MODEL IMPLEMENTATION** section.

Here's a ready-to-paste implementation using Hugging Face's `transformers` pipeline:

```python
# ============================================================
# MODEL IMPLEMENTATION — Hugging Face Transformers
# ============================================================
import os
import torch
from threading import Lock

_HF_MODEL = os.getenv("HF_ASR_MODEL", "openai/whisper-base")
_DEVICE = os.getenv("WHISPER_DEVICE", "cpu")

_pipe = None
_pipe_lock = Lock()


def _get_pipeline():
    """Lazy-load the Hugging Face ASR pipeline (thread-safe, one-time)."""
    global _pipe
    if _pipe is None:
        with _pipe_lock:
            if _pipe is None:
                from transformers import pipeline

                _pipe = pipeline(
                    "automatic-speech-recognition",
                    model=_HF_MODEL,
                    device=_DEVICE if _DEVICE != "cpu" else -1,
                    torch_dtype=torch.float16 if _DEVICE == "cuda" else torch.float32,
                )
    return _pipe


def transcribe(audio_path: str, language: str | None = None) -> TranscriptionResult:
    """Transcribe using Hugging Face transformers pipeline."""
    if not os.path.isfile(audio_path):
        raise FileNotFoundError(f"Audio file not found: {audio_path}")

    pipe = _get_pipeline()

    # Generate kwargs for the model
    generate_kwargs = {}
    if language:
        generate_kwargs["language"] = language

    result = pipe(
        audio_path,
        return_timestamps=True,
        generate_kwargs=generate_kwargs,
    )

    segments: list[Segment] = []
    full_text_parts: list[str] = []

    if "chunks" in result:
        for chunk in result["chunks"]:
            text = chunk["text"].strip()
            if not text:
                continue
            start, end = chunk.get("timestamp", (0.0, 0.0))
            segments.append(
                Segment(
                    text=text,
                    start=float(start or 0.0),
                    end=float(end or 0.0),
                    speaker=None,
                    confidence=None,
                )
            )
            full_text_parts.append(text)
    else:
        # No timestamps available
        full_text_parts.append(result.get("text", "").strip())

    return TranscriptionResult(
        segments=segments,
        full_text=" ".join(full_text_parts).strip(),
        language=language or "auto",
        duration_seconds=0.0,  # Pipeline doesn't report duration
    )
```

### Step 3: Set the model in your `.env`

```bash
# Pick any Hugging Face ASR model:
HF_ASR_MODEL=openai/whisper-base         # Small & fast
# HF_ASR_MODEL=openai/whisper-large-v3   # Best quality, needs GPU
# HF_ASR_MODEL=facebook/wav2vec2-large-960h  # English only, fast
# HF_ASR_MODEL=openai/whisper-medium     # Good middle ground

WHISPER_DEVICE=cpu                        # or "cuda" if you have a GPU
```

### Popular Hugging Face ASR models:

| Model | Size | Speed | Quality | Language |
|-------|------|-------|---------|----------|
| `openai/whisper-tiny` | 39M params | Very fast | Basic | Multilingual |
| `openai/whisper-base` | 74M params | Fast | Good | Multilingual |
| `openai/whisper-small` | 244M params | Medium | Better | Multilingual |
| `openai/whisper-medium` | 769M params | Slow | Great | Multilingual |
| `openai/whisper-large-v3` | 1.5B params | Very slow (needs GPU) | Best | Multilingual |
| `facebook/wav2vec2-large-960h` | 315M | Fast | Good | English only |

### Step 4: First run downloads the model

The first time you transcribe something, Hugging Face will download the model (this can take a few minutes depending on size). After that, it's cached locally in `~/.cache/huggingface/`.

---

## 6. Using the API with API Keys

### Step 1: Create an account

```bash
curl -X POST http://localhost:8000/api/v1/auth/register \
  -H "Content-Type: application/json" \
  -d '{"email": "you@example.com", "password": "yourpassword123"}'
```

Response:
```json
{
  "id": "abc-123-...",
  "email": "you@example.com",
  "tier": "free",
  "is_active": true
}
```

### Step 2: Log in to get a token

```bash
curl -X POST http://localhost:8000/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email": "you@example.com", "password": "yourpassword123"}'
```

Response:
```json
{
  "access_token": "eyJ...(long string)...",
  "refresh_token": "eyJ...(long string)...",
  "token_type": "bearer"
}
```

**Save that `access_token`!** You'll need it in the next step.

### Step 3: Create an API Key

```bash
curl -X POST http://localhost:8000/api/v1/keys \
  -H "Authorization: Bearer YOUR_ACCESS_TOKEN_HERE" \
  -H "Content-Type: application/json" \
  -d '{"name": "My First Key"}'
```

Response:
```json
{
  "id": "key-abc-123",
  "name": "My First Key",
  "key_prefix": "ti_abc12345de",
  "key": "ti_abc12345defghij_full_secret_key_here",
  "is_active": true
}
```

> ⚠️ **IMPORTANT**: Copy the `key` value immediately! It is shown only once and cannot be retrieved later.

### Step 4: Use the API Key

Now you can use the API key instead of the JWT token. Just add the `X-API-Key` header:

#### Transcribe from a URL:
```bash
curl -X POST http://localhost:8000/api/v1/transcribe \
  -H "X-API-Key: ti_abc12345defghij_full_secret_key_here" \
  -H "Content-Type: application/json" \
  -d '{"url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ"}'
```

#### Upload a file:
```bash
curl -X POST http://localhost:8000/api/v1/transcribe/upload \
  -H "X-API-Key: ti_abc12345defghij_full_secret_key_here" \
  -F "file=@/path/to/your/audio.mp3"
```

#### Check job status:
```bash
curl http://localhost:8000/api/v1/jobs/JOB_ID_HERE \
  -H "X-API-Key: ti_abc12345defghij_full_secret_key_here"
```

Response when done:
```json
{
  "id": "job-xyz",
  "status": "completed",
  "progress": 100,
  "result": {
    "full_text": "Hello world, this is the transcription...",
    "language": "en",
    "duration_seconds": 120.5,
    "segments": [
      {"text": "Hello world", "start": 0.0, "end": 1.5, "speaker": null}
    ]
  }
}
```

#### List all your jobs:
```bash
curl "http://localhost:8000/api/v1/jobs?page=1&page_size=10" \
  -H "X-API-Key: ti_abc12345defghij_full_secret_key_here"
```

#### Export transcript (SRT, VTT, TXT, JSON):
```bash
curl "http://localhost:8000/api/v1/jobs/JOB_ID/export?format=srt" \
  -H "X-API-Key: ti_abc12345defghij_full_secret_key_here" \
  -o subtitles.srt
```

#### Search across all your transcriptions:
```bash
curl "http://localhost:8000/api/v1/search?q=hello+world" \
  -H "X-API-Key: ti_abc12345defghij_full_secret_key_here"
```

#### Check your usage/quota:
```bash
curl http://localhost:8000/api/v1/usage \
  -H "X-API-Key: ti_abc12345defghij_full_secret_key_here"
```

---

## 7. Docker Setup (One-Command)

If you don't want to install anything manually, use Docker:

```bash
cd transcribe-it

# Create a .env file in the root
echo "SECRET_KEY=$(python -c 'import secrets;print(secrets.token_urlsafe(48))')" > .env
echo "ENCRYPTION_KEY=$(python -c 'import secrets;print(secrets.token_urlsafe(48))')" >> .env
echo "WEB_PORT=8080" >> .env

# Start everything
docker compose up --build
```

This starts:
- **Redis** — task queue
- **Backend** — API server on port 8000 (internal)
- **Worker** — processes transcription jobs
- **Frontend** — web UI on port 8080

Open **http://localhost:8080** in your browser.

---

## 8. Troubleshooting

### "Module not found" errors
```bash
pip install -e .   # re-install dependencies
```

### "Redis connection refused"
Make sure Redis is running:
```bash
docker run -d --name redis -p 6379:6379 redis:7-alpine
```
Or set `CELERY_TASK_ALWAYS_EAGER=true` in `.env` to skip Redis entirely.

### "FFmpeg not found"
Install FFmpeg and make sure it's on your PATH:
```bash
ffmpeg -version   # should print version info
```

### First transcription is slow
The Whisper model downloads on first use (~150MB for "base"). Subsequent runs are fast.

### GPU not being used
1. Make sure you installed the CUDA version of PyTorch
2. Set `WHISPER_DEVICE=cuda` in your `.env`
3. Check: `python -c "import torch; print(torch.cuda.is_available())"`

### "Token expired" error
Your access token lasts 30 minutes. Either:
- Use an API key (doesn't expire) — recommended for scripts
- Call `/auth/refresh` with your refresh token to get a new access token

### Port 8000 already in use
```bash
uvicorn app.main:app --reload --port 8001
```

---

## Quick Reference Card

| Action | Endpoint | Auth |
|--------|----------|------|
| Register | `POST /api/v1/auth/register` | None |
| Login | `POST /api/v1/auth/login` | None |
| Create API Key | `POST /api/v1/keys` | JWT only |
| Transcribe URL | `POST /api/v1/transcribe` | JWT or API Key |
| Upload file | `POST /api/v1/transcribe/upload` | JWT or API Key |
| Job status | `GET /api/v1/jobs/{id}` | JWT or API Key |
| List jobs | `GET /api/v1/jobs` | JWT or API Key |
| Export | `GET /api/v1/jobs/{id}/export?format=srt` | JWT or API Key |
| Search | `GET /api/v1/search?q=...` | JWT or API Key |
| Usage/Quota | `GET /api/v1/usage` | JWT or API Key |
| Health check | `GET /health` | None |
