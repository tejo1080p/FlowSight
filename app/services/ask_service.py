"""Ask service: runs the agent and turns its progress into events for the UI and the SSE endpoint."""

import hashlib
import logging
import re
import time
from collections.abc import Iterator

from app.core.config import get_settings
from app.core.db import session_scope
from app.models import AnswerCache
from app.services.agents.ask_graph import STEP_LABELS, stream_steps
from app.services.llm import LlmUnavailableError

logger = logging.getLogger(__name__)

EXAMPLE_QUESTIONS = [
    "Which suppliers caused the most late shipments in Q3 2026?",
    "What was the monthly revenue and gross margin % over the last 12 months?",
    "Which carrier has the worst on-time delivery rate?",
    "Which products are out of stock right now, and in which warehouse?",
    "How did the late-shipment rate in the West region change month by month?",
    "What were the top 10 products by revenue in October and November 2026?",
]
FRIENDLY_LLM_DOWN = (
    "The AI service is busy right now (free-tier limit). Try one of the example questions, "
    "which have saved answers, or try again in a minute."
)


class QuestionError(ValueError):
    pass


def normalize(question: str) -> str:
    return re.sub(r"\s+", " ", question.strip().lower()).rstrip("?. ")


def question_key(question: str) -> str:
    return hashlib.sha256(normalize(question).encode()).hexdigest()


def validate(question: str) -> str:
    q = (question or "").strip()
    if len(q) < 5:
        raise QuestionError("Please type a question of at least 5 characters.")
    if len(q) > get_settings().max_question_chars:
        raise QuestionError(f"Please keep questions under {get_settings().max_question_chars} characters.")
    return q


def _cached_payload(question: str) -> dict | None:
    try:
        with session_scope() as s:
            row = s.get(AnswerCache, question_key(question))
            return dict(row.payload) if row else None
    except Exception as e:
        logger.warning("answer cache read failed: %s", e)
        return None


def save_cached_payload(question: str, payload: dict) -> None:
    with session_scope() as s:
        s.merge(AnswerCache(question_key=question_key(question), question=question, payload=payload))


def _step_detail(node: str, delta: dict) -> tuple[str, str]:
    if node == "plan":
        return "done", (delta.get("plan") or {}).get("intent", "")
    if node == "write_sql":
        n = delta.get("attempts", 1)
        return "done", (delta.get("sql_explanation") or "") + (f" (attempt {n})" if n > 1 else "")
    if node == "run_sql":
        if delta.get("error"):
            return "error", delta["error"][:200]
        return "done", f"{len(delta.get('rows', []))} rows" + (" (limited to 200)" if delta.get("truncated") else "")
    if node == "check":
        if delta.get("feedback"):
            return "warn", "The result did not fully answer the question, rewriting the query"
        return "done", "Result answers the question"
    return "done", ""


def ask_events(question: str, use_cache: bool = True) -> Iterator[dict]:
    """Yields {"type": "step", ...} events while the agent works, then one {"type": "final", "payload": ...}."""
    q = validate(question)
    if use_cache and (cached := _cached_payload(q)):
        for st in cached.get("steps", []):
            yield {"type": "step", **st}
            time.sleep(0.15)  # short replay so the step list still reads naturally
        cached["cached"] = True
        yield {"type": "final", "payload": cached}
        return

    steps: list[dict] = []
    started = time.perf_counter()
    try:
        for node, delta, ms in stream_steps(q):
            if node == "__final__":
                payload = _payload(q, delta, steps, int((time.perf_counter() - started) * 1000))
                yield {"type": "final", "payload": payload}
                return
            status, detail = _step_detail(node, delta)
            step = {"key": node, "label": STEP_LABELS.get(node, node), "status": status, "ms": ms, "detail": detail}
            steps.append(step)
            yield {"type": "step", **step}
    except LlmUnavailableError as e:
        logger.error("all llm providers failed: %s", e)
        yield {"type": "final", "payload": _error_payload(q, steps, FRIENDLY_LLM_DOWN)}
    except Exception:
        logger.exception("ask failed")
        yield {
            "type": "final",
            "payload": _error_payload(q, steps, "Something went wrong while answering. Please try again."),
        }


def ask(question: str, use_cache: bool = True) -> dict:
    final = {}
    for ev in ask_events(question, use_cache=use_cache):
        if ev["type"] == "final":
            final = ev["payload"]
    return final


def _payload(q: str, state: dict, steps: list[dict], total_ms: int) -> dict:
    ans = state.get("answer") or {}
    error = state.get("error")
    return {
        "question": q,
        "answer": ans.get("answer")
        if not error
        else "I could not build a working query for this question. "
        "Try rephrasing it with a table or metric name, or pick an example.",
        "key_points": ans.get("key_points", []) if not error else [],
        "follow_ups": ans.get("follow_ups", [])[:3],
        "sql": state.get("sql", ""),
        "columns": state.get("columns", []),
        "rows": state.get("rows", []),
        "truncated": bool(state.get("truncated")),
        "chart": state.get("chart"),
        "steps": steps,
        "llm": state.get("llm", []),
        "total_ms": total_ms,
        "cached": False,
        "error": error,
    }


def _error_payload(q: str, steps: list[dict], message: str) -> dict:
    return {
        "question": q,
        "answer": message,
        "key_points": [],
        "follow_ups": [],
        "sql": "",
        "columns": [],
        "rows": [],
        "truncated": False,
        "chart": None,
        "steps": steps,
        "llm": [],
        "total_ms": 0,
        "cached": False,
        "error": message,
    }
