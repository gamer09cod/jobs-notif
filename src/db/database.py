"""SQLAlchemy engine, session factory, and ORM mapping for SQLite."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from sqlite3 import Connection as SQLiteConnection

from sqlalchemy import DateTime, String, create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker


class Base(DeclarativeBase):
    """Declarative base for notifier tables."""


class JobListingRecord(Base):
    """Persisted job listing. Mirrors `JobListing` plus notification state.

    `id` is the SHA-256 identity hash and is the primary key, so re-inserts
    of the same company+title are rejected. `notified_at` is NULL until the
    digest email for this row succeeds.
    """

    __tablename__ = "job_listings"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    title: Mapped[str] = mapped_column(String, nullable=False)
    company: Mapped[str] = mapped_column(String, nullable=False)
    url: Mapped[str] = mapped_column(String, nullable=False)
    published_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    source: Mapped[str] = mapped_column(String, nullable=False)
    notified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


def _sqlite_url(database_path: str) -> str:
    path = Path(database_path).expanduser()
    if not path.is_absolute():
        path = Path.cwd() / path
    path.parent.mkdir(parents=True, exist_ok=True)
    return f"sqlite:///{path.resolve().as_posix()}"


def _apply_sqlite_pragmas(
    dbapi_connection: SQLiteConnection,
    _connection_record: object,
) -> None:
    cursor = dbapi_connection.cursor()
    try:
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute("PRAGMA journal_mode=WAL")
    finally:
        cursor.close()


def create_sqlite_engine(database_path: str) -> Engine:
    """Create a sync SQLite engine and ensure the parent directory exists."""

    engine = create_engine(_sqlite_url(database_path), echo=False)
    event.listen(engine, "connect", _apply_sqlite_pragmas)
    return engine


def create_session_factory(engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def init_db(engine: Engine) -> None:
    """Create tables if they do not already exist."""

    Base.metadata.create_all(engine)


def setup_database(database_path: str) -> tuple[Engine, sessionmaker[Session]]:
    """Create the engine, apply schema, and return a session factory."""

    engine = create_sqlite_engine(database_path)
    init_db(engine)
    return engine, create_session_factory(engine)


@contextmanager
def session_scope(session_factory: sessionmaker[Session]) -> Iterator[Session]:
    """Commit on success, roll back on error, always close the session."""

    session = session_factory()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
