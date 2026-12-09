import pytest

from app.services.sql_guard import SqlGuardError, guard_sql
from eval.guard_cases import ALLOWED, BLOCKED


@pytest.mark.parametrize("sql", BLOCKED)
def test_blocked_queries_are_refused(sql: str) -> None:
    with pytest.raises(SqlGuardError):
        guard_sql(sql)


@pytest.mark.parametrize("sql", ALLOWED)
def test_safe_queries_pass(sql: str) -> None:
    assert guard_sql(sql).sql.upper().startswith(("SELECT", "WITH"))


def test_limit_is_added_when_missing() -> None:
    g = guard_sql("SELECT * FROM orders")
    assert g.limit_applied and g.sql.upper().endswith("LIMIT 200")


def test_large_limit_is_lowered() -> None:
    g = guard_sql("SELECT * FROM orders LIMIT 100000")
    assert g.limit_applied and "LIMIT 200" in g.sql.upper()


def test_small_limit_is_kept() -> None:
    g = guard_sql("SELECT * FROM orders LIMIT 7")
    assert not g.limit_applied and "LIMIT 7" in g.sql.upper()


def test_cte_names_are_not_treated_as_tables() -> None:
    g = guard_sql("WITH x AS (SELECT * FROM orders) SELECT * FROM x")
    assert g.tables == ["orders"]


def test_trailing_semicolon_is_fine() -> None:
    assert guard_sql("SELECT 1 FROM orders;").tables == ["orders"]
