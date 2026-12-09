"""REST API v1. Routers stay thin: validate input, call a service, return a schema."""

import json
from collections.abc import Iterator
from datetime import date

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import StreamingResponse

from app.core.config import get_settings
from app.core.ratelimit import limiter
from app.schemas.api import AskRequest, AskResponse, Page, SqlValidateRequest, SqlValidateResponse
from app.services import ask_service, kpi_service, report_service, risk_service
from app.services.sql_guard import SqlGuardError, guard_sql

router = APIRouter(prefix="/api/v1")
RATE = get_settings().ask_rate_limit


def _range(start: date | None, end: date | None) -> tuple[date, date]:
    f = kpi_service.default_filter()
    s, e = start or f.start, end or f.end
    if s > e:
        raise HTTPException(422, "start must be on or before end")
    return s, e


@router.get("/examples", tags=["ask"], summary="Example questions with saved answers")
def examples() -> list[str]:
    return ask_service.EXAMPLE_QUESTIONS


@router.post("/ask", response_model=AskResponse, tags=["ask"], summary="Ask a question in plain English")
@limiter.limit(RATE)
def ask(request: Request, body: AskRequest) -> dict:
    try:
        return ask_service.ask(body.question, use_cache=body.use_cache)
    except ask_service.QuestionError as e:
        raise HTTPException(422, str(e)) from e


def _sse(question: str) -> Iterator[str]:
    try:
        for ev in ask_service.ask_events(question):
            yield f"event: {ev['type']}\ndata: {json.dumps(ev, default=str)}\n\n"
    except ask_service.QuestionError as e:
        yield f"event: error\ndata: {json.dumps({'message': str(e)})}\n\n"


@router.get(
    "/ask/stream",
    tags=["ask"],
    summary="Ask with live agent steps (Server-Sent Events)",
    description="Streams `step` events (Planning, Writing SQL, Running query, Checking answer) "
    "and one `final` event with the answer, SQL, rows and chart spec.",
)
@limiter.limit(RATE)
def ask_stream(request: Request, question: str = Query(min_length=5, max_length=500)) -> StreamingResponse:
    return StreamingResponse(
        _sse(question), media_type="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"}
    )


@router.post(
    "/sql/validate",
    response_model=SqlValidateResponse,
    tags=["safety"],
    summary="Check a query against the read-only SQL guard (does not run it)",
)
def validate_sql(body: SqlValidateRequest) -> SqlValidateResponse:
    try:
        g = guard_sql(body.sql, row_limit=get_settings().sql_row_limit)
        return SqlValidateResponse(allowed=True, sql=g.sql, tables=g.tables, limit_applied=g.limit_applied)
    except SqlGuardError as e:
        return SqlValidateResponse(allowed=False, reason=str(e))


@router.get("/kpis", tags=["kpis"], summary="Revenue, gross margin %, on-time %, inventory turnover + monthly trend")
def kpis(
    start: date | None = None,
    end: date | None = None,
    region: str | None = Query(None, pattern="^(North|South|East|West)$"),
) -> dict:
    s, e = _range(start, end)
    return kpi_service.summary(kpi_service.KpiFilter(s, e, region))


@router.get("/risk/suppliers", response_model=Page, tags=["risk"], summary="Suppliers ranked by weighted risk score")
def risk_suppliers(
    start: date | None = None,
    end: date | None = None,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
) -> Page:
    s, e = _range(start, end)
    return Page(items=risk_service.supplier_scores(s, e)[offset : offset + limit], limit=limit, offset=offset)


@router.get("/risk/heatmap", tags=["risk"], summary="Late-shipment % by supplier and month")
def risk_heatmap(start: date | None = None, end: date | None = None) -> dict:
    return risk_service.heatmap(*_range(start, end))


@router.get("/risk/anomalies", tags=["risk"], summary="Supplier-months with unusual late rates (z-score >= 2)")
def risk_anomalies(start: date | None = None, end: date | None = None) -> list[dict]:
    return risk_service.anomalies(*_range(start, end))


@router.get("/risk/below-reorder", response_model=Page, tags=["risk"], summary="Stock lines at or below reorder level")
def below_reorder(limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0)) -> Page:
    from app.repositories.analytics_repo import items_below_reorder

    return Page(items=items_below_reorder(limit, offset), limit=limit, offset=offset)


@router.post("/reports/weekly", tags=["reports"], summary="Generate and save the weekly executive report")
@limiter.limit("3/minute")
def weekly_report(request: Request, week_start: date | None = None) -> dict:
    return report_service.generate_weekly(week_start)


@router.get("/reports", response_model=Page, tags=["reports"], summary="Saved reports, newest first")
def reports(limit: int = Query(20, ge=1, le=100), offset: int = Query(0, ge=0)) -> Page:
    return Page(items=report_service.list_reports(limit, offset), limit=limit, offset=offset)


@router.get("/reports/search", tags=["reports"], summary="Semantic search over saved reports (ChromaDB)")
def search_reports(q: str = Query(min_length=2, max_length=200), k: int = Query(5, ge=1, le=20)) -> list[dict]:
    return report_service.ReportIndex.get().search(q, k)


# Alias kept for the path named in the project brief.
legacy_router = APIRouter()
legacy_router.add_api_route("/api/ask/stream", ask_stream, methods=["GET"], include_in_schema=False)
