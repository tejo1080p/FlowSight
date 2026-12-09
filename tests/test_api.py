import os

import pytest
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)
needs_pg = pytest.mark.skipif(
    not os.environ.get("DATABASE_URL", "").startswith("postgresql"), reason="needs the Postgres database"
)


def test_health() -> None:
    r = client.get("/health")
    assert r.status_code == 200 and r.json() == {"status": "ok"}


def test_docs_and_openapi_describe_v1() -> None:
    assert client.get("/docs").status_code == 200
    paths = client.get("/openapi.json").json()["paths"]
    assert "/api/v1/ask" in paths and "/api/v1/ask/stream" in paths


def test_examples_returns_six_questions() -> None:
    assert len(client.get("/api/v1/examples").json()) == 6


def test_validate_endpoint_blocks_write_and_allows_select() -> None:
    bad = client.post("/api/v1/sql/validate", json={"sql": "DROP TABLE orders"}).json()
    ok = client.post("/api/v1/sql/validate", json={"sql": "SELECT * FROM orders"}).json()
    assert bad["allowed"] is False and "SELECT" in bad["reason"]
    assert ok["allowed"] is True and ok["limit_applied"] is True


def test_ask_rejects_short_question() -> None:
    assert client.post("/api/v1/ask", json={"question": "hi"}).status_code == 422


def test_home_page_renders() -> None:
    r = client.get("/")
    assert r.status_code == 200 and "FlowSight" in r.text


@needs_pg
def test_kpis_endpoint() -> None:
    d = client.get("/api/v1/kpis?region=West").json()
    assert d["orders"] > 0 and 0 < d["on_time_pct"] < 100 and len(d["months"]) == 12


@needs_pg
def test_risk_ranking_puts_planted_bad_suppliers_first() -> None:
    items = client.get("/api/v1/risk/suppliers?limit=5").json()["items"]
    assert items[0]["severity"] == "CRITICAL" and items[0]["score"] >= items[-1]["score"]
