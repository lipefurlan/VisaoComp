"""Consultas agregadas reaproveitadas por mais de um endpoint."""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.imagem import Anotacao


def contar_caixas(sessao: Session, imagem_ids: list[int]) -> dict[int, int]:
    """Caixas por imagem, numa consulta so - evita o N+1 da galeria."""
    if not imagem_ids:
        return {}
    linhas = sessao.execute(
        select(Anotacao.imagem_id, func.count(Anotacao.id))
        .where(Anotacao.imagem_id.in_(imagem_ids))
        .group_by(Anotacao.imagem_id)
    ).all()
    return dict(linhas)
