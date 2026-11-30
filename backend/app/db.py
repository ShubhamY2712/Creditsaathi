"""Database engine. SQLite file on the laptop; Postgres when DATABASE_URL is set (online copy)."""
import os
from pathlib import Path

from sqlalchemy.pool import NullPool
from sqlmodel import Session, SQLModel, create_engine

DEFAULT_SQLITE = f"sqlite:///{Path(__file__).resolve().parents[1] / 'creditsaathi.db'}"


def _url():
    url = os.environ.get("DATABASE_URL") or os.environ.get("POSTGRES_URL") or DEFAULT_SQLITE
    # Hosted Postgres providers give postgres:// or postgresql://; SQLAlchemy needs the psycopg driver name.
    for prefix in ("postgres://", "postgresql://"):
        if url.startswith(prefix):
            return "postgresql+psycopg://" + url[len(prefix):]
    return url


DATABASE_URL = _url()

if DATABASE_URL.startswith("sqlite"):
    engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
else:
    # Serverless functions open short-lived connections; don't keep a pool between requests.
    engine = create_engine(DATABASE_URL, poolclass=NullPool)


def init_db():
    from . import models  # noqa: F401  (registers the table)
    SQLModel.metadata.create_all(engine)


def get_session():
    with Session(engine) as session:
        yield session
