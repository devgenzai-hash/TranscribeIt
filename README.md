# TranscribeIt

A self-hosted video/audio transcription service with a web UI, a REST API, RAG-ready storage in ChromaDB, and a Chat-with-AI experience over your transcriptions. Bring your own transcription model and your own LLM provider — both are swappable in a **single file** each.

## Features

- **Web UI** — paste a URL (YouTube, Instagram, Reddit, X, TikTok, Vimeo, Google Drive, Dropbox, OneDrive, direct URLs) or upload media. Get a timestamped transcript with optional speaker labels.
- **REST API** — every UI feature is also available via `X-API-Key` auth.
- **RAG storage** — each transcript segment is embedded and indexed in ChromaDB, scoped to the owning user.
- **Chat with AI** — streaming, multi-turn chat with RAG context. Pick from NVIDIA, OpenAI, OpenRouter, Ollama, LlamaCpp (all OpenAI-compatible).
- **Free tier** — 5 transcriptions / 30 minutes, enforced server-side and shared between UI + API.

## Stack

| Layer | Tech |
|---|---|
| Backend | FastAPI · SQLAlchemy 2 · Pydantic v2 · Celery + Redis · ChromaDB |
| Transcription | faster-whisper (default), see [`backend/app/model_engine.py`](backend/app/model_engine.py) |
| LLM | OpenAI-compatible providers, see [`backend/app/llm_engine.py`](backend/app/llm_engine.py) |
| Embeddings | sentence-transformers, see [`backend/app/embedding_engine.py`](backend/app/embedding_engine.py) |
| Frontend | React 19 + Vite + TypeScript + Tailwind |
| Infra | Docker Compose (Redis, backend, worker, frontend) |

## Project layout

```
transcribe-it/
├── backend/         FastAPI app + Celery worker + Alembic
│   └── app/
│       ├── model_engine.py        ⭐ swap transcription model
│       ├── embedding_engine.py    ⭐ swap embedding model
│       ├── llm_engine.py          ⭐ swap LLM provider
│       ├── api/                   HTTP endpoints
│       ├── auth/                  JWT + API key auth
│       ├── db_models/             SQLAlchemy models
│       ├── services/              downloader, audio, vector store, chat orchestration
│       └── worker/                Celery app + transcription pipeline
├── frontend/        React + Vite SPA
└── docker-compose.yml
```

## Quick start (Docker)

```bash
cp backend/.env.example .env
# REQUIRED — generate strong random values:
#   python -c "import secrets;print(secrets.token_urlsafe(64))"
# and set SECRET_KEY and ENCRYPTION_KEY in .env.

docker compose up --build
```

Open <http://localhost:8080> for the UI and <http://localhost:8080/api/v1/...> for the API (proxied through the frontend container's nginx).

## Local development

### Backend

```bash
cd backend
python -m venv .venv && . .venv/Scripts/activate    # Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -e ".[dev]"
cp .env.example .env       # then edit SECRET_KEY and ENCRYPTION_KEY

# Run the API
uvicorn app.main:app --reload --port 8000

# Run the worker (in a second shell)
celery -A app.worker.celery_app:celery_app worker --loglevel=INFO --concurrency=2
```

You also need `ffmpeg` and a local Redis (`docker run -p 6379:6379 redis:7-alpine`).

### Frontend

```bash
cd frontend
npm install
npm run dev      # http://localhost:5173 (proxies /api → http://localhost:8000)
```

## Swapping models

- **Transcription** — edit [`backend/app/model_engine.py`](backend/app/model_engine.py). The file ships with faster-whisper and includes commented examples for OpenAI Whisper API and HuggingFace Inference API. Keep the `transcribe()` signature and `TranscriptionResult` shape stable.
- **Embeddings** — edit [`backend/app/embedding_engine.py`](backend/app/embedding_engine.py). Keep `embed(texts) -> list[list[float]]`.
- **LLM provider** — set `LLM_PROVIDER` / `LLM_BASE_URL` / `LLM_API_KEY` / `LLM_MODEL` in the env, or let each user configure it from the UI (`Settings → LLM Provider`). Per-user API keys are encrypted at rest with `ENCRYPTION_KEY`.

## REST API

All endpoints accept either a JWT (`Authorization: Bearer …`) or an API key (`X-API-Key: sk_live_…`). See [`backend/app/api`](backend/app/api/) for full schemas; OpenAPI is exposed at `/docs` outside production.

```
POST   /api/v1/auth/register
POST   /api/v1/auth/login              -> { access_token, refresh_token }
POST   /api/v1/auth/refresh
GET    /api/v1/auth/me

POST   /api/v1/transcribe              { url, language? }
POST   /api/v1/transcribe/upload       multipart: file
GET    /api/v1/jobs                    ?page=&page_size=
GET    /api/v1/jobs/{id}
GET    /api/v1/jobs/{id}/export        ?format=srt|vtt|txt|json
GET    /api/v1/usage

POST   /api/v1/search                  { query, job_ids?, top_k? }

POST   /api/v1/chat                    { message, conversation_id?, job_ids?, stream? }   (SSE)
GET    /api/v1/chat/conversations
GET    /api/v1/chat/conversations/{id}/messages
DELETE /api/v1/chat/conversations/{id}

GET    /api/v1/llm/providers
GET    /api/v1/llm/config
PUT    /api/v1/llm/config              { provider, api_key?, base_url?, model, temperature, max_tokens }
POST   /api/v1/llm/test                { provider, api_key?, base_url?, model? }

GET    /api/v1/keys
POST   /api/v1/keys                    { name }     -> includes the full key ONCE
DELETE /api/v1/keys/{id}
```

## Security notes

- `SECRET_KEY` signs JWTs and HMACs API key hashes. `ENCRYPTION_KEY` (independent) protects at-rest secrets via Fernet.
- API keys are stored as HMAC-SHA256 hashes and the full key is shown only once at creation time.
- Passwords are hashed with bcrypt.
- The URL downloader refuses non-HTTP(S) schemes and rejects any URL that resolves to a private/loopback/link-local address (SSRF mitigation). HTTP redirects are revalidated.
- File uploads are size-capped (`MAX_UPLOAD_SIZE_MB`), extension-whitelisted, and given randomized server-side filenames.
- All ChromaDB queries are filtered by `user_id`; cross-tenant data leakage is prevented at the vector store layer.
- CORS is locked to `ALLOWED_ORIGINS`. Standard security headers (HSTS in production, `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy`) are sent on every response.
- The API runs as a non-root user inside the container.

## Migrations

```bash
cd backend
alembic revision --autogenerate -m "describe change"
alembic upgrade head
```

On first run the app calls `create_all` automatically so a fresh install just works.

## Switching to PostgreSQL

Change `DATABASE_URL` to e.g. `postgresql+asyncpg://user:pass@host:5432/transcribe`. No code changes required.

## License

MIT
