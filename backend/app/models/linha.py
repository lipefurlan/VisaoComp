from __future__ import annotations

from typing import TYPE_CHECKING, Any

from sqlalchemy import JSON, Boolean, Float, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, CriadoEmMixin

if TYPE_CHECKING:
    from app.models.empresa import Empresa


class Linha(Base, CriadoEmMixin):
    """Linha de producao. `turnos_json` substitui o 'Cronograma' do DETEKTA (§2.2)."""

    __tablename__ = "linhas"

    id: Mapped[int] = mapped_column(primary_key=True)
    empresa_id: Mapped[int] = mapped_column(ForeignKey("empresas.id"), nullable=False, index=True)
    nome: Mapped[str] = mapped_column(String(120), nullable=False)
    turnos_json: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    meta_latencia_ms: Mapped[int] = mapped_column(Integer, default=500, nullable=False)
    custo_unitario_nc: Mapped[float | None] = mapped_column(Float, nullable=True)
    limite_taxa_nc_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    ativo: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    empresa: Mapped[Empresa] = relationship(back_populates="linhas")
