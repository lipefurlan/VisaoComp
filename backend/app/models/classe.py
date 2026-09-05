from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import Boolean, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base

if TYPE_CHECKING:
    from app.models.imagem import Anotacao
    from app.models.projeto import Projeto

# Tableau 10, o padrao do §6.1.
PALETA_PADRAO = (
    "#4E79A7",
    "#F28E2B",
    "#E15759",
    "#76B7B2",
    "#59A14F",
    "#EDC948",
    "#B07AA1",
    "#FF9DA7",
    "#9C755F",
    "#BAB0AC",
)


class Classe(Base):
    """Invariante do §6.1: `class_id` = linha de classes.txt = chave de `names`."""

    __tablename__ = "classes"
    __table_args__ = (
        UniqueConstraint("projeto_id", "class_id", name="uq_classe_class_id"),
        UniqueConstraint("projeto_id", "nome", name="uq_classe_nome"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    projeto_id: Mapped[int] = mapped_column(ForeignKey("projetos.id"), nullable=False, index=True)
    class_id: Mapped[int] = mapped_column(Integer, nullable=False)
    nome: Mapped[str] = mapped_column(String(80), nullable=False)
    cor: Mapped[str] = mapped_column(String(7), default=PALETA_PADRAO[0], nullable=False)
    eh_defeito: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    ordem: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    projeto: Mapped[Projeto] = relationship(back_populates="classes")
    anotacoes: Mapped[list[Anotacao]] = relationship(back_populates="classe")
