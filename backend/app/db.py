"""Engine, sessao e Base do SQLAlchemy.

Invariante do §7: somente a API escreve em `app.db`. Os workers escrevem arquivos.
"""

from __future__ import annotations

from collections.abc import Iterator

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.config import obter_config
from app.models.base import Base

_cfg = obter_config()

engine = create_engine(
    _cfg.DATABASE_URL,
    future=True,
    connect_args={"check_same_thread": False, "timeout": 15},
)


@event.listens_for(Engine, "connect")
def _pragmas_sqlite(dbapi_conn, _record) -> None:
    """WAL + chaves estrangeiras. WAL deixa a leitura concorrer com o EventWriter."""
    cur = dbapi_conn.cursor()
    cur.execute("PRAGMA journal_mode=WAL")
    cur.execute("PRAGMA foreign_keys=ON")
    cur.execute("PRAGMA synchronous=NORMAL")
    cur.close()


SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False, future=True)


def obter_sessao() -> Iterator[Session]:
    """Dependencia do FastAPI. Endpoints sao `def` (sincronos, threadpool)."""
    sessao = SessionLocal()
    try:
        yield sessao
    finally:
        sessao.close()


__all__ = ["Base", "SessionLocal", "engine", "obter_sessao"]
