"""Read-only SQL guard for LLM-written queries.

Layer 1 (here): parse with sqlglot and allow exactly one SELECT statement over the business
tables, no writes, no locks, no system catalogs, no dangerous functions; force LIMIT <= 200.
Layer 2 (database): the query runs as a role that only has SELECT on the business tables,
with default_transaction_read_only=on and statement_timeout=10s.
"""

from dataclasses import dataclass

import sqlglot
from sqlglot import exp

from app.models import BUSINESS_TABLES

BLOCKED_NODES: tuple[type[exp.Expression], ...] = (
    exp.Insert,
    exp.Update,
    exp.Delete,
    exp.Merge,
    exp.Create,
    exp.Drop,
    exp.Alter,
    exp.Command,
    exp.Into,
    exp.Lock,
    exp.TruncateTable,
    exp.Grant,
    exp.Copy,
    exp.Set,
    exp.Use,
    exp.Transaction,
    exp.Commit,
    exp.Rollback,
)
BLOCKED_FUNCTIONS = {
    "pg_sleep",
    "pg_read_file",
    "pg_read_binary_file",
    "pg_ls_dir",
    "lo_import",
    "lo_export",
    "dblink",
    "pg_terminate_backend",
    "pg_cancel_backend",
    "set_config",
    "current_setting",
    "pg_stat_file",
    "query_to_xml",
    "copy",
}


class SqlGuardError(ValueError):
    """Raised with a user-friendly reason when a query is refused."""


@dataclass
class GuardedSql:
    sql: str
    tables: list[str]
    limit_applied: bool


def guard_sql(sql: str, row_limit: int = 200, allowed_tables: list[str] | None = None) -> GuardedSql:
    allowed = {t.lower() for t in (allowed_tables or BUSINESS_TABLES)}
    text = (sql or "").strip().rstrip(";").strip()
    if not text:
        raise SqlGuardError("The query is empty.")
    try:
        statements = [s for s in sqlglot.parse(text, read="postgres") if s is not None]
    except sqlglot.errors.ParseError as e:
        raise SqlGuardError(f"The query could not be parsed: {str(e).splitlines()[0][:160]}") from e
    if len(statements) != 1:
        raise SqlGuardError("Only one statement is allowed per query.")
    tree = statements[0]

    if not isinstance(tree, exp.Query):
        raise SqlGuardError("Only SELECT queries are allowed.")
    for node in tree.walk():
        if isinstance(node, BLOCKED_NODES):
            raise SqlGuardError(f"{type(node).__name__.upper()} is not allowed; FlowSight is read-only.")
        if isinstance(node, exp.Func):
            name = (node.sql_name() if not isinstance(node, exp.Anonymous) else node.name).lower()
            if name in BLOCKED_FUNCTIONS:
                raise SqlGuardError(f"The function {name}() is not allowed.")

    cte_names = {c.alias_or_name.lower() for c in tree.find_all(exp.CTE)}
    tables = []
    for t in tree.find_all(exp.Table):
        name = t.name.lower()
        if name in cte_names:
            continue
        schema = (t.db or "").lower()
        if schema and schema != "public":
            raise SqlGuardError(f"Schema '{schema}' is not allowed.")
        if name not in allowed:
            raise SqlGuardError(f"Table '{name}' is not available. Allowed tables: {', '.join(sorted(allowed))}.")
        tables.append(name)
    if not tables:
        raise SqlGuardError("The query must read from at least one business table.")

    limit_applied = False
    limit_node = tree.args.get("limit")
    current = None
    if limit_node is not None:
        try:
            current = int(limit_node.expression.this) if isinstance(limit_node, exp.Limit) else None
        except (AttributeError, TypeError, ValueError):
            current = None
    if current is None or current > row_limit:
        tree = tree.limit(row_limit, copy=False) if limit_node is None else _replace_limit(tree, row_limit)
        limit_applied = True

    return GuardedSql(sql=tree.sql(dialect="postgres"), tables=sorted(set(tables)), limit_applied=limit_applied)


def _replace_limit(tree: exp.Query, row_limit: int) -> exp.Query:
    tree.set("limit", exp.Limit(expression=exp.Literal.number(row_limit)))
    return tree
