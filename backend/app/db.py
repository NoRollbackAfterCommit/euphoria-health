"""Database access. Plain SQL over SQLAlchemy Core; the schema lives in db/schema.sql.

Helpers return plain dicts so routers stay short:
    rows = q(db, "select * from core.patient where org_id = :org", org=user.org_id)
"""
from collections.abc import Iterator
from typing import Any

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Connection

from .config import settings

engine = create_engine(settings.database_url, pool_pre_ping=True, future=True)


def get_db() -> Iterator[Connection]:
    with engine.begin() as conn:
        yield conn


def q(db: Connection, sql: str, **params: Any) -> list[dict]:
    return [dict(r._mapping) for r in db.execute(text(sql), params)]


def q1(db: Connection, sql: str, **params: Any) -> dict | None:
    row = db.execute(text(sql), params).first()
    return dict(row._mapping) if row else None


def scalar(db: Connection, sql: str, **params: Any) -> Any:
    return db.execute(text(sql), params).scalar()


def run(db: Connection, sql: str, **params: Any) -> int:
    return db.execute(text(sql), params).rowcount
