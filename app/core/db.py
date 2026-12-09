"""Database engines.

- `engine`: owner role. Used for migrations, the LLM cache, saved reports and fixed KPI queries.
- `readonly_engine`: a Postgres role that can only SELECT the business tables, with
  `default_transaction_read_only=on` and `statement_timeout=10s` set on the role itself.
  Every LLM-written query runs here, so even a guard bypass cannot write or run forever.
"""

from collections.abc import Iterator
from contextlib import contextmanager
from functools import lru_cache

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings


def _make_engine(url: str) -> Engine:
    kwargs: dict = {"pool_pre_ping": True}
    if url.startswith("postgresql"):
        kwargs.update(pool_size=3, max_overflow=2, pool_recycle=280)
    return create_engine(url, **kwargs)


@lru_cache
def get_engine() -> Engine:
    return _make_engine(get_settings().database_url)


@lru_cache
def get_readonly_engine() -> Engine:
    s = get_settings()
    return _make_engine(s.readonly_database_url or s.database_url)


@lru_cache
def _session_factory() -> sessionmaker[Session]:
    return sessionmaker(bind=get_engine(), expire_on_commit=False)


@contextmanager
def session_scope() -> Iterator[Session]:
    session = _session_factory()()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
