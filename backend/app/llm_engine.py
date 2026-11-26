"""
LLM ENGINE — Chat with AI
==========================
The ONLY file that handles LLM chat logic. All supported providers expose an
OpenAI-compatible Chat Completions API, so the same client works everywhere —
swap by changing `provider` / `base_url` / `api_key` / `model`.

Public contract:
    chat(messages, ...)            -> ChatResponse
    stream_chat(messages, ...)     -> Generator[str]
    test_connection(provider, ...) -> {"ok": bool, ...}
"""
from __future__ import annotations

import os
from collections.abc import Generator
from dataclasses import dataclass, field

from openai import OpenAI

# ============================================================
# Public contract — do not change.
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
    usage: dict = field(default_factory=dict)


# ============================================================
# Providers
# ============================================================

PROVIDERS: dict[str, dict[str, str]] = {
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

DEFAULT_PROVIDER = os.getenv("LLM_PROVIDER", "nvidia")
DEFAULT_API_KEY = os.getenv("LLM_API_KEY", "")
DEFAULT_BASE_URL = os.getenv(
    "LLM_BASE_URL", PROVIDERS.get(DEFAULT_PROVIDER, PROVIDERS["nvidia"])["base_url"]
)
DEFAULT_MODEL = os.getenv(
    "LLM_MODEL", PROVIDERS.get(DEFAULT_PROVIDER, PROVIDERS["nvidia"])["default_model"]
)
DEFAULT_TEMPERATURE = float(os.getenv("LLM_TEMPERATURE", "0.7"))
DEFAULT_MAX_TOKENS = int(os.getenv("LLM_MAX_TOKENS", "4096"))


def list_providers() -> list[str]:
    return list(PROVIDERS.keys())


def _resolve(
    provider: str | None, api_key: str | None, base_url: str | None, model: str | None
) -> tuple[str, str, str, str]:
    provider = provider or DEFAULT_PROVIDER
    if provider not in PROVIDERS:
        raise ValueError(f"Unknown LLM provider: {provider}")
    base_url = base_url or PROVIDERS[provider]["base_url"]
    api_key = api_key or DEFAULT_API_KEY
    if provider in ("ollama", "llamacpp") and not api_key:
        api_key = "not-needed"
    model = model or PROVIDERS[provider]["default_model"] or DEFAULT_MODEL
    return provider, api_key, base_url, model


def _get_client(api_key: str, base_url: str) -> OpenAI:
    return OpenAI(api_key=api_key, base_url=base_url, timeout=60.0, max_retries=2)


def _serialize(messages: list[ChatMessage]) -> list[dict]:
    return [{"role": m.role, "content": m.content} for m in messages]


def chat(
    messages: list[ChatMessage],
    *,
    model: str | None = None,
    provider: str | None = None,
    api_key: str | None = None,
    base_url: str | None = None,
    temperature: float | None = None,
    max_tokens: int | None = None,
) -> ChatResponse:
    provider, api_key, base_url, model = _resolve(provider, api_key, base_url, model)
    client = _get_client(api_key, base_url)
    temperature = temperature if temperature is not None else DEFAULT_TEMPERATURE
    max_tokens = max_tokens or DEFAULT_MAX_TOKENS

    resp = client.chat.completions.create(
        model=model,
        messages=_serialize(messages),
        temperature=temperature,
        max_tokens=max_tokens,
        stream=False,
    )
    choice = resp.choices[0]
    return ChatResponse(
        content=choice.message.content or "",
        model=resp.model,
        provider=provider,
        usage={
            "prompt_tokens": getattr(resp.usage, "prompt_tokens", 0) if resp.usage else 0,
            "completion_tokens": getattr(resp.usage, "completion_tokens", 0)
            if resp.usage
            else 0,
        },
    )


def stream_chat(
    messages: list[ChatMessage],
    *,
    model: str | None = None,
    provider: str | None = None,
    api_key: str | None = None,
    base_url: str | None = None,
    temperature: float | None = None,
    max_tokens: int | None = None,
) -> Generator[str, None, None]:
    provider, api_key, base_url, model = _resolve(provider, api_key, base_url, model)
    client = _get_client(api_key, base_url)
    temperature = temperature if temperature is not None else DEFAULT_TEMPERATURE
    max_tokens = max_tokens or DEFAULT_MAX_TOKENS

    stream = client.chat.completions.create(
        model=model,
        messages=_serialize(messages),
        temperature=temperature,
        max_tokens=max_tokens,
        stream=True,
    )
    for chunk in stream:
        if not chunk.choices:
            continue
        delta = chunk.choices[0].delta
        if delta and delta.content:
            yield delta.content


def test_connection(
    provider: str,
    *,
    api_key: str | None = None,
    base_url: str | None = None,
    model: str | None = None,
) -> dict:
    try:
        result = chat(
            messages=[ChatMessage(role="user", content="Reply with the single word: hello.")],
            provider=provider,
            api_key=api_key,
            base_url=base_url,
            model=model,
            max_tokens=10,
            temperature=0.0,
        )
        return {"ok": True, "model": result.model, "provider": result.provider}
    except Exception as exc:  # noqa: BLE001 — we want to surface any provider error
        return {"ok": False, "error": str(exc)[:500]}
