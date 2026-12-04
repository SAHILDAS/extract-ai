"""Persistence for immutable definitions and auditable record snapshots."""

import os
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import ClassVar
from uuid import uuid4

import simplejson as json
from sqlalchemy import (
    JSON,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    create_engine,
    event,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column

ROOT = Path(__file__).resolve().parents[2]


def uid():
    return uuid4().hex


def now():
    return datetime.now(UTC).isoformat(timespec="milliseconds")


class Base(DeclarativeBase):
    pass


class Schema(Base):
    __tablename__ = "schemas"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    name: Mapped[str] = mapped_column(String(120))
    archived: Mapped[bool] = mapped_column(default=False)
    created_at: Mapped[str] = mapped_column(String(32), default=now)


class SchemaVersion(Base):
    __tablename__ = "schema_versions"
    __table_args__ = (UniqueConstraint("schema_id", "version"),)
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    schema_id: Mapped[str] = mapped_column(ForeignKey("schemas.id"))
    version: Mapped[int] = mapped_column(Integer)
    definition: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[str] = mapped_column(String(32), default=now)


class Document(Base):
    __tablename__ = "documents"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    name: Mapped[str] = mapped_column(String(180))
    text: Mapped[str] = mapped_column(Text)
    pages: Mapped[list] = mapped_column(JSON)
    meta: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[str] = mapped_column(String(32), default=now)


class Job(Base):
    __tablename__ = "extraction_jobs"
    __table_args__ = (Index("ix_jobs_schema_method", "schema_version_id", "method"),)
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    schema_version_id: Mapped[str] = mapped_column(ForeignKey("schema_versions.id"))
    document_id: Mapped[str] = mapped_column(ForeignKey("documents.id"), index=True)
    parent_id: Mapped[str | None] = mapped_column(
        ForeignKey("extraction_jobs.id", ondelete="SET NULL")
    )
    method: Mapped[str] = mapped_column(String(20))
    provider: Mapped[str | None] = mapped_column(String(30))
    status: Mapped[str] = mapped_column(String(20))
    review_status: Mapped[str] = mapped_column(String(20), index=True)
    original: Mapped[dict] = mapped_column(JSON)
    current: Mapped[dict] = mapped_column(JSON)
    revision: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[str] = mapped_column(String(32), default=now, index=True)
    __mapper_args__: ClassVar = {
        "version_id_col": revision,
        "version_id_generator": False,
    }


class ReviewAction(Base):
    __tablename__ = "review_actions"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    job_id: Mapped[str] = mapped_column(
        ForeignKey("extraction_jobs.id", ondelete="CASCADE"), index=True
    )
    revision: Mapped[int] = mapped_column(Integer)
    field: Mapped[str | None] = mapped_column(String(50))
    action: Mapped[str] = mapped_column(String(25))
    detail: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[str] = mapped_column(String(32), default=now)


class EvaluationRun(Base):
    __tablename__ = "evaluation_runs"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    dataset: Mapped[str] = mapped_column(String(60))
    method: Mapped[str] = mapped_column(String(20))
    provider: Mapped[str | None] = mapped_column(String(30))
    metrics: Mapped[dict] = mapped_column(JSON)
    schemas: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[str] = mapped_column(String(32), default=now)


class EvaluationResult(Base):
    __tablename__ = "evaluation_results"
    __table_args__ = (UniqueConstraint("run_id", "case_id"),)
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    run_id: Mapped[str] = mapped_column(
        ForeignKey("evaluation_runs.id", ondelete="CASCADE")
    )
    case_id: Mapped[str] = mapped_column(String(30))
    detail: Mapped[dict] = mapped_column(JSON)


def database_url():
    data_dir = ROOT / "data"
    data_dir.mkdir(exist_ok=True)
    return os.getenv(
        "EXTRACTAI_DATABASE_URL", f"sqlite:///{data_dir / 'extractai.sqlite3'}"
    )


def make_engine(url=None):
    engine = create_engine(
        url or database_url(),
        json_serializer=json.dumps,
        json_deserializer=lambda value: json.loads(value, use_decimal=True),
    )
    if engine.dialect.name == "sqlite":

        @event.listens_for(engine, "connect")
        def configure_sqlite(connection, _record):
            cursor = connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.execute("PRAGMA busy_timeout=5000")
            cursor.close()

    return engine


engine = make_engine()


@contextmanager
def transaction(bind):
    with Session(bind) as session, session.begin():
        yield session
