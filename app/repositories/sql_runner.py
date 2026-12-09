"""Runs guarded, LLM-written SQL on the read-only connection."""

import datetime as dt
import decimal
import time
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy import text

from app.core.config import get_settings
from app.core.db import get_readonly_engine


@dataclass
class QueryResult:
    columns: list[str]
    rows: list[list[Any]]
    elapsed_ms: int
    truncated: bool = False
    meta: dict = field(default_factory=dict)


def _clean(v: Any) -> Any:
    if isinstance(v, decimal.Decimal):
        return float(v)
    if isinstance(v, (dt.date, dt.datetime)):
        return v.isoformat()
    return v


def run_readonly(sql: str) -> QueryResult:
    s = get_settings()
    engine = get_readonly_engine()
    t0 = time.perf_counter()
    with engine.connect() as conn:
        if engine.dialect.name == "postgresql":
            # Belt and braces: the role already enforces these.
            conn.execute(text("SET TRANSACTION READ ONLY"))
            conn.execute(text(f"SET LOCAL statement_timeout = {int(s.sql_timeout_ms)}"))
        res = conn.execute(text(sql))
        cols = list(res.keys())
        rows = [[_clean(v) for v in r] for r in res.fetchmany(s.sql_row_limit + 1)]
        conn.rollback()
    truncated = len(rows) > s.sql_row_limit
    return QueryResult(cols, rows[: s.sql_row_limit], int((time.perf_counter() - t0) * 1000), truncated)
