from __future__ import annotations

from typing import TYPE_CHECKING, Any

from sqlalchemy import JSON, Boolean, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, CriadoEmMixin

if TYPE_CHECKING:
    from app.models.licenca import Licenca
    from app.models.linha import Linha
    from app.models.usuario import Usuario


class Empresa(Base, CriadoEmMixin):
    __tablename__ = "empresas"

    id: Mapped[int] = mapped_column(primary_key=True)
    nome: Mapped[str] = mapped_column(String(120), nullable=False)
    slug: Mapped[str] = mapped_column(String(60), unique=True, nullable=False, index=True)
    fuso: Mapped[str] = mapped_column(String(60), default="America/Sao_Paulo", nullable=False)
    config_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    ativo: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    usuarios: Mapped[list[Usuario]] = relationship(back_populates="empresa")
    licencas: Mapped[list[Licenca]] = relationship(back_populates="empresa")
    linhas: Mapped[list[Linha]] = relationship(back_populates="empresa")
