"""Create the read-only Postgres role used for every LLM-written query and save READONLY_DATABASE_URL to .env.

The role can only SELECT the business tables (not llm_cache/answer_cache/reports), every transaction is
read-only by default, and statements are cancelled after 10 s. Never prints the password.
Usage: python -m scripts.create_readonly_role
"""

import pathlib
import secrets
from urllib.parse import urlsplit, urlunsplit

import psycopg
from psycopg import sql

from app.core.config import get_settings
from app.models import BUSINESS_TABLES

ROLE = "flowsight_reader"


def main() -> None:
    owner_url = get_settings().database_url.replace("postgresql+psycopg://", "postgresql://", 1)
    password = secrets.token_urlsafe(32)
    with psycopg.connect(owner_url, autocommit=True) as conn, conn.cursor() as cur:
        cur.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (ROLE,))
        stmt = "ALTER ROLE {} WITH LOGIN PASSWORD {}" if cur.fetchone() else "CREATE ROLE {} WITH LOGIN PASSWORD {}"
        cur.execute(sql.SQL(stmt).format(sql.Identifier(ROLE), sql.Literal(password)))
        cur.execute("SELECT current_database()")
        db = cur.fetchone()[0]
        cur.execute(sql.SQL("GRANT CONNECT ON DATABASE {} TO {}").format(sql.Identifier(db), sql.Identifier(ROLE)))
        cur.execute(sql.SQL("GRANT USAGE ON SCHEMA public TO {}").format(sql.Identifier(ROLE)))
        cur.execute(sql.SQL("REVOKE ALL ON ALL TABLES IN SCHEMA public FROM {}").format(sql.Identifier(ROLE)))
        for t in BUSINESS_TABLES:
            cur.execute(sql.SQL("GRANT SELECT ON {} TO {}").format(sql.Identifier(t), sql.Identifier(ROLE)))
        cur.execute(sql.SQL("ALTER ROLE {} SET default_transaction_read_only = on").format(sql.Identifier(ROLE)))
        cur.execute(sql.SQL("ALTER ROLE {} SET statement_timeout = '10s'").format(sql.Identifier(ROLE)))

    parts = urlsplit(get_settings().database_url)
    host = parts.netloc.split("@", 1)[1]
    ro_url = urlunsplit((parts.scheme, f"{ROLE}:{password}@{host}", parts.path, parts.query, ""))
    env = pathlib.Path(".env")
    lines = [ln for ln in env.read_text(encoding="utf-8").splitlines() if not ln.startswith("READONLY_DATABASE_URL=")]
    lines.append(f"READONLY_DATABASE_URL={ro_url}")
    env.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"role {ROLE} ready; SELECT on {len(BUSINESS_TABLES)} tables; READONLY_DATABASE_URL written to .env")


if __name__ == "__main__":
    main()
