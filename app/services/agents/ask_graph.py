"""Ask agent: a LangGraph workflow (reused shape from the original DataAnalystAgent).

plan -> write_sql -> run_sql --(error, retries left)--> write_sql
                         \--> check_answer --(result does not answer, retries left)--> write_sql
                                         \--> END
"""

import time
from datetime import date
from typing import Any, TypedDict

from langgraph.graph import END, StateGraph
from pydantic import BaseModel, Field

from app.core.config import get_settings
from app.repositories.sql_runner import run_readonly
from app.services import llm
from app.services.agents.schema_doc import SCHEMA_DOC, SQL_RULES
from app.services.chart import choose_chart
from app.services.sql_guard import SqlGuardError, guard_sql


# ---------- structured outputs (Pydantic, as in the original code)
class QueryPlan(BaseModel):
    intent: str = Field(description="What the user wants, in one sentence")
    tables: list[str] = Field(description="Tables needed")
    metrics: list[str] = Field(default_factory=list, description="Metrics to compute")
    dimensions: list[str] = Field(default_factory=list, description="Group-by dimensions")
    time_period: str | None = Field(default=None, description="Explicit date range, e.g. 2026-07-01 to 2026-09-30")


class SqlDraft(BaseModel):
    sql: str = Field(description="A single PostgreSQL SELECT statement")
    explanation: str = Field(description="One sentence on how the query answers the question")


class AnswerDraft(BaseModel):
    answers_question: bool = Field(description="True if the result rows actually answer the question")
    issue: str | None = Field(default=None, description="If not, what is wrong with the query")
    answer: str = Field(description="2-4 plain sentences answering the question with the key numbers")
    key_points: list[str] = Field(default_factory=list, description="Up to 3 short findings")
    follow_ups: list[str] = Field(default_factory=list, description="3 short follow-up questions")


class AskState(TypedDict, total=False):
    question: str
    today: str
    plan: dict
    sql: str
    sql_explanation: str
    columns: list[str]
    rows: list[list[Any]]
    truncated: bool
    error: str | None
    feedback: str | None
    attempts: int
    answer: dict
    llm: list[dict]


SYSTEM = "You are FlowSight, a careful supply-chain data analyst. You answer only from the database."


def _llm_meta(state: AskState, res: llm.LlmResult) -> list[dict]:
    return [*state.get("llm", []), {"provider": res.provider, "model": res.model, "cached": res.cached}]


def plan_node(state: AskState) -> AskState:
    prompt = (
        f"Today is {state['today']}.\n{SCHEMA_DOC}\nQuestion: {state['question']}\n"
        "Plan how to answer it with SQL: tables, metrics, dimensions and the exact date range if any."
    )
    res = llm.complete(prompt, QueryPlan, tier="fast", system=SYSTEM)
    return {"plan": res.data.model_dump(), "llm": _llm_meta(state, res), "attempts": 0}


def write_sql_node(state: AskState) -> AskState:
    fix = ""
    if state.get("feedback"):
        fix = (
            f"\nYour previous query was:\n{state.get('sql')}\nIt failed or did not answer the question: "
            f"{state['feedback']}\nWrite a corrected query."
        )
    prompt = (
        f"Today is {state['today']}.\n{SCHEMA_DOC}\n{SQL_RULES}\nPlan: {state['plan']}\n"
        f"Question: {state['question']}{fix}"
    )
    res = llm.complete(prompt, SqlDraft, tier="strong", system=SYSTEM)
    return {
        "sql": res.data.sql,
        "sql_explanation": res.data.explanation,
        "llm": _llm_meta(state, res),
        "attempts": state.get("attempts", 0) + 1,
        "error": None,
    }


def run_sql_node(state: AskState) -> AskState:
    s = get_settings()
    try:
        guarded = guard_sql(state["sql"], row_limit=s.sql_row_limit)
    except SqlGuardError as e:
        return {"error": f"Refused by the read-only guard: {e}", "feedback": str(e)}
    try:
        result = run_readonly(guarded.sql)
    except Exception as e:  # DB error text goes back to the SQL writer
        msg = str(getattr(e, "orig", e)).splitlines()[0][:300]
        return {"sql": guarded.sql, "error": f"Database error: {msg}", "feedback": msg}
    return {
        "sql": guarded.sql,
        "columns": result.columns,
        "rows": result.rows,
        "truncated": result.truncated,
        "error": None,
        "feedback": None,
    }


def route_after_run(state: AskState) -> str:
    if state.get("error"):
        return "retry" if state.get("attempts", 0) <= get_settings().sql_max_retries else "end"
    return "check"


def check_node(state: AskState) -> AskState:
    rows = state.get("rows", [])
    preview = "\n".join(str(r) for r in rows[:25])
    prompt = (
        f"Question: {state['question']}\nSQL used:\n{state['sql']}\nColumns: {state.get('columns')}\n"
        f"Rows ({len(rows)} total, first 25):\n{preview}\n\n"
        "First decide whether these rows answer the question. Then write the answer for a supply-chain manager: "
        "plain words, real numbers from the rows (₹ for money, % for rates), no SQL jargon, no markdown tables."
    )
    res = llm.complete(prompt, AnswerDraft, tier="strong", system=SYSTEM)
    out: AskState = {"answer": res.data.model_dump(), "llm": _llm_meta(state, res)}
    if not res.data.answers_question and state.get("attempts", 0) <= get_settings().sql_max_retries:
        out["feedback"] = res.data.issue or "The result does not answer the question."
    else:
        out["feedback"] = None
    return out


def route_after_check(state: AskState) -> str:
    return "retry" if state.get("feedback") else "end"


def build_graph():
    g = StateGraph(AskState)
    g.add_node("plan", plan_node)
    g.add_node("write_sql", write_sql_node)
    g.add_node("run_sql", run_sql_node)
    g.add_node("check", check_node)
    g.set_entry_point("plan")
    g.add_edge("plan", "write_sql")
    g.add_edge("write_sql", "run_sql")
    g.add_conditional_edges("run_sql", route_after_run, {"retry": "write_sql", "check": "check", "end": END})
    g.add_conditional_edges("check", route_after_check, {"retry": "write_sql", "end": END})
    return g.compile()


STEP_LABELS = {"plan": "Planning", "write_sql": "Writing SQL", "run_sql": "Running query", "check": "Checking answer"}
_GRAPH = None


def get_graph():
    global _GRAPH
    if _GRAPH is None:
        _GRAPH = build_graph()
    return _GRAPH


def stream_steps(question: str):
    """Yield (node_name, state_update, elapsed_ms) as each node finishes, then the final state."""
    state: AskState = {"question": question, "today": date.today().isoformat(), "llm": []}
    t0 = time.perf_counter()
    for update in get_graph().stream(state, stream_mode="updates"):
        for node, delta in update.items():
            state.update(delta or {})
            yield node, delta or {}, int((time.perf_counter() - t0) * 1000)
            t0 = time.perf_counter()
    state["chart"] = choose_chart(state.get("columns", []), state.get("rows", [])) if state.get("rows") else None
    yield "__final__", state, 0
