from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import JSON, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, CriadoEmMixin

if TYPE_CHECKING:
    from app.models.empresa import Empresa


class Licenca(Base, CriadoEmMixin):
    """Licenca assinada Ed25519 (§16). A chave privada nunca entra no repositorio."""

    __tablename__ = "licencas"

    id: Mapped[int] = mapped_column(primary_key=True)
    empresa_id: Mapped[int] = mapped_column(ForeignKey("empresas.id"), nullable=False, index=True)
    chave: Mapped[str] = mapped_column(Text, nullable=False)  # JWT EdDSA
    jti: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    plano: Mapped[str] = mapped_column(String(40), default="completo", nullable=False)
    modulos_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    max_cameras: Mapped[int | None] = mapped_column(Integer, nullable=True)
    max_projetos: Mapped[int | None] = mapped_column(Integer, nullable=True)
    emitida_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    expira_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    empresa: Mapped[Empresa] = relationship(back_populates="licencas")
