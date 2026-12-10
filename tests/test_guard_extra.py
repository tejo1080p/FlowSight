"""More attack shapes for the SQL guard (found during the review)."""

import pytest

from app.services.sql_guard import SqlGuardError, guard_sql

REFUSED = [
    "SELECT * FROM orders FOR UPDATE",
    "WITH d AS (DELETE FROM orders RETURNING *) SELECT * FROM d",
    "SELECT * FROM orders o, pg_shadow",
    "SELECT * FROM pg_catalog.pg_tables",
    "SELECT * FROM orders WHERE id IN (SELECT id FROM answer_cache)",
    "SELECT current_setting('x') FROM orders",
    'SELECT * FROM "orders" AS o JOIN "pg_authid" a ON true',
    "SELECT (SELECT string_agg(x::text, ',') FROM generate_series(1, 100000000) x) FROM orders",
    "EXPLAIN ANALYZE SELECT * FROM orders",
]


@pytest.mark.parametrize("sql", REFUSED)
def test_more_attacks_are_refused(sql: str) -> None:
    with pytest.raises(SqlGuardError):
        guard_sql(sql)


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT * FROM orders LIMIT ALL",
        "SELECT * FROM orders FETCH FIRST 100000 ROWS ONLY",
        "SELECT * FROM orders OFFSET 5 LIMIT 100000",
    ],
)
def test_row_cap_cannot_be_dodged(sql: str) -> None:
    assert "LIMIT 200" in guard_sql(sql).sql.upper()
