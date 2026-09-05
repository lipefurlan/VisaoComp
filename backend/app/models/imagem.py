from __future__ import annotations

import enum
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, CriadoEmMixin

if TYPE_CHECKING:
    from app.models.classe import Classe
    from app.models.projeto import Projeto
    from app.models.sessao import SessaoCaptura


class StatusImagem(enum.StrEnum):
    sem_rotulo = "sem_rotulo"
    rascunho = "rascunho"
    revisada = "revisada"


class OrigemAnotacao(enum.StrEnum):
    manual = "manual"
    modelo = "modelo"
    import_ = "import"


class Imagem(Base, CriadoEmMixin):
    __tablename__ = "imagens"
    # sha256 unico por projeto: reenviar a mesma foto e ignorado e reportado (§6.2).
    __table_args__ = (UniqueConstraint("projeto_id", "sha256", name="uq_imagem_sha"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    projeto_id: Mapped[int] = mapped_column(ForeignKey("projetos.id"), nullable=False, index=True)
    sessao_id: Mapped[int] = mapped_column(
        ForeignKey("sessoes_captura.id"), nullable=False, index=True
    )

    arquivo: Mapped[str] = mapped_column(String(400), nullable=False)  # versao de trabalho 1600px
    arquivo_original: Mapped[str | None] = mapped_column(String(400), nullable=True)
    thumb: Mapped[str] = mapped_column(String(400), nullable=False)
    largura: Mapped[int] = mapped_column(Integer, nullable=False)  # pos-resize
    altura: Mapped[int] = mapped_column(Integer, nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    nome_original: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[StatusImagem] = mapped_column(
        Enum(StatusImagem, native_enum=False, length=20),
        default=StatusImagem.sem_rotulo,
        nullable=False,
    )
    # Negativo explicito: txt vazio. Diferente de `sem_rotulo`, que e ausencia de
    # informacao - o split trata os dois de formas opostas (§6.4).
    sem_objetos: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    capturado_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    projeto: Mapped[Projeto] = relationship(back_populates="imagens")
    sessao: Mapped[SessaoCaptura] = relationship(back_populates="imagens")
    anotacoes: Mapped[list[Anotacao]] = relationship(
        back_populates="imagem", cascade="all, delete-orphan"
    )


class Anotacao(Base, CriadoEmMixin):
    """Caixa em coordenadas YOLO normalizadas (centro + tamanho), 6 casas."""

    __tablename__ = "anotacoes"

    id: Mapped[int] = mapped_column(primary_key=True)
    imagem_id: Mapped[int] = mapped_column(ForeignKey("imagens.id"), nullable=False, index=True)
    classe_id: Mapped[int] = mapped_column(ForeignKey("classes.id"), nullable=False, index=True)
    xc: Mapped[float] = mapped_column(Float, nullable=False)
    yc: Mapped[float] = mapped_column(Float, nullable=False)
    w: Mapped[float] = mapped_column(Float, nullable=False)
    h: Mapped[float] = mapped_column(Float, nullable=False)
    origem: Mapped[OrigemAnotacao] = mapped_column(
        Enum(OrigemAnotacao, native_enum=False, length=20),
        default=OrigemAnotacao.manual,
        nullable=False,
    )
    conf: Mapped[float | None] = mapped_column(Float, nullable=True)
    modelo_id: Mapped[int | None] = mapped_column(Integer, nullable=True)

    imagem: Mapped[Imagem] = relationship(back_populates="anotacoes")
    classe: Mapped[Classe] = relationship(back_populates="anotacoes")
