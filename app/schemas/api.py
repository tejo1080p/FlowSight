"""Pydantic request/response models for the REST API (shown in /docs)."""

from typing import Any

from pydantic import BaseModel, Field


class AskRequest(BaseModel):
    question: str = Field(
        min_length=5, max_length=500, examples=["Which suppliers caused the most late shipments in Q3 2026?"]
    )
    use_cache: bool = Field(default=True, description="Use saved answers for the demo example questions")


class Step(BaseModel):
    key: str
    label: str
    status: str
    ms: int
    detail: str = ""


class AskResponse(BaseModel):
    question: str
    answer: str | None
    key_points: list[str] = []
    follow_ups: list[str] = []
    sql: str = ""
    columns: list[str] = []
    rows: list[list[Any]] = []
    truncated: bool = False
    chart: dict | None = None
    steps: list[Step] = []
    llm: list[dict] = []
    total_ms: int = 0
    cached: bool = False
    error: str | None = None


class SqlValidateRequest(BaseModel):
    sql: str = Field(max_length=5000, examples=["SELECT carrier, COUNT(*) FROM shipments GROUP BY carrier"])


class SqlValidateResponse(BaseModel):
    allowed: bool
    sql: str | None = None
    tables: list[str] = []
    limit_applied: bool = False
    reason: str | None = None


class Page(BaseModel):
    items: list[dict]
    limit: int
    offset: int
