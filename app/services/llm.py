"""One LLM layer for the whole app.

- Providers through LangChain: Groq (primary) and Gemini (fallback).
- Every call: 30 s timeout, one retry, then the next provider in the chain.
- Responses are cached in Postgres (`llm_cache`, key = sha256 of model tier + schema + prompt),
  so repeated demo questions cost nothing and still work when a free quota runs out.
"""

import hashlib
import json
import logging
import time
from dataclasses import dataclass
from typing import Any, Literal

from pydantic import BaseModel

from app.core.config import get_settings
from app.core.logging import log_event

logger = logging.getLogger(__name__)
Tier = Literal["strong", "fast"]


class LlmUnavailableError(RuntimeError):
    """All providers failed."""


@dataclass
class LlmResult:
    data: Any
    provider: str
    model: str
    cached: bool
    latency_ms: int


def _cache_key(tier: str, schema: type[BaseModel] | None, system: str, prompt: str) -> str:
    schema_sig = json.dumps(schema.model_json_schema(), sort_keys=True) if schema else "text"
    raw = json.dumps([tier, schema_sig, system, prompt])
    return hashlib.sha256(raw.encode()).hexdigest()


def _cache_get(key: str) -> dict | None:
    try:
        from app.core.db import session_scope
        from app.models import LlmCache

        with session_scope() as s:
            row = s.get(LlmCache, key)
            return {"response": row.response, "provider": row.provider, "model": row.model} if row else None
    except Exception as e:  # cache must never break a request
        logger.warning("llm cache read failed: %s", e)
        return None


def _cache_put(key: str, provider: str, model: str, response: dict) -> None:
    try:
        from app.core.db import session_scope
        from app.models import LlmCache

        with session_scope() as s:
            s.merge(LlmCache(key=key, provider=provider, model=model, response=response))
    except Exception as e:
        logger.warning("llm cache write failed: %s", e)


def _providers(tier: Tier) -> list[tuple[str, str, Any]]:
    """Ordered (provider, model, chat_model) chain."""
    s = get_settings()
    chain: list[tuple[str, str, Any]] = []
    if s.groq_api_key:
        from langchain_groq import ChatGroq

        model = s.groq_model if tier == "strong" else s.groq_fast_model
        chain.append(
            (
                "groq",
                model,
                ChatGroq(model=model, api_key=s.groq_api_key, temperature=0, timeout=s.llm_timeout_s, max_retries=1),
            )
        )
    if s.gemini_api_key:
        from langchain_google_genai import ChatGoogleGenerativeAI

        for model in (s.gemini_model, s.gemini_lite_model):
            chain.append(
                (
                    "gemini",
                    model,
                    ChatGoogleGenerativeAI(
                        model=model,
                        google_api_key=s.gemini_api_key,
                        temperature=0,
                        timeout=s.llm_timeout_s,
                        max_retries=1,
                    ),
                )
            )
    return chain


def _invoke(chat: Any, provider: str, schema: type[BaseModel] | None, messages: list[tuple[str, str]]) -> Any:
    if schema is None:
        out = chat.invoke(messages)
        content = out.content
        if isinstance(content, list):  # Gemini can return content parts
            content = "".join(p.get("text", "") if isinstance(p, dict) else str(p) for p in content)
        return str(content).strip()
    try:
        return chat.with_structured_output(schema, method="json_schema").invoke(messages)
    except Exception as e:
        if provider != "groq":
            raise
        logger.info("groq json_schema failed (%s), retrying with function calling", type(e).__name__)
        return chat.with_structured_output(schema, method="function_calling").invoke(messages)


def complete(
    prompt: str, schema: type[BaseModel] | None = None, tier: Tier = "strong", system: str = "", use_cache: bool = True
) -> LlmResult:
    key = _cache_key(tier, schema, system, prompt)
    use_cache = use_cache and get_settings().llm_cache_enabled
    if use_cache:
        hit = _cache_get(key)
        if hit:
            data = schema.model_validate(hit["response"]["value"]) if schema else hit["response"]["value"]
            return LlmResult(data, hit["provider"], hit["model"], True, 0)

    messages = [("system", system)] if system else []
    messages.append(("human", prompt))
    errors = []
    for provider, model, chat in _providers(tier):
        t0 = time.perf_counter()
        try:
            data = _invoke(chat, provider, schema, messages)
            if data is None:
                raise ValueError("empty structured output")
            ms = int((time.perf_counter() - t0) * 1000)
            log_event(logger, "llm_call", provider=provider, model=model, latency_ms=ms, tier=tier)
            value = data.model_dump() if schema else data
            if use_cache:
                _cache_put(key, provider, model, {"value": value})
            return LlmResult(data, provider, model, False, ms)
        except Exception as e:
            errors.append(f"{provider}/{model}: {type(e).__name__}: {str(e)[:160]}")
            logger.warning("llm provider failed, trying next: %s", errors[-1])
    raise LlmUnavailableError("; ".join(errors) or "No LLM provider configured")
