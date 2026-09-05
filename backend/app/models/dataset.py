from __future__ import annotations

import enum
from typing import TYPE_CHECKING, Any

from sqlalchemy import (
    JSON,
    Enum,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, CriadoEmMixin

if TYPE_CHECKING:
    from app.models.imagem import Imagem
    from app.models.projeto import Projeto


class ModoSplit(enum.StrEnum):
    aleatorio = "aleatorio"
    por_sessao = "por_sessao"
    importado = "importado"


class Particao(enum.StrEnum):
    train = "train"
    val = "val"
    test = "test"


class Dataset(Base, CriadoEmMixin):
    """Versao IMUTAVEL de um conjunto de treino (§6.4).

    Imutavel por materializacao, nao por convencao: a pasta `datasets/vN` tem
    hardlinks das imagens e copia congelada dos rotulos, e `hash_conteudo` fecha
    o conjunto. Qualquer mudanca depois vira uma versao nova - o `POST /treinos`
    recalcula o hash e recusa treinar sobre pasta divergente.
    """

    __tablename__ = "datasets"
    __table_args__ = (UniqueConstraint("projeto_id", "versao", name="uq_dataset_versao"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    projeto_id: Mapped[int] = mapped_column(ForeignKey("projetos.id"), nullable=False, index=True)
    versao: Mapped[int] = mapped_column(Integer, nullable=False)
    nome: Mapped[str] = mapped_column(String(120), nullable=False)
    modo: Mapped[ModoSplit] = mapped_column(
        Enum(ModoSplit, native_enum=False, length=20), nullable=False
    )
    proporcao_treino: Mapped[float] = mapped_column(Float, default=0.8, nullable=False)
    seed: Mapped[int | None] = mapped_column(Integer, nullable=True)
    incluir_sem_rotulo: Mapped[bool] = mapped_column(default=False, nullable=False)

    sessoes_val_json: Mapped[list[int]] = mapped_column(JSON, default=list, nullable=False)
    sessoes_teste_json: Mapped[list[int]] = mapped_column(JSON, default=list, nullable=False)

    n_treino: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    n_val: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    n_teste: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    caixas_por_classe_json: Mapped[dict[str, Any]] = mapped_column(
        JSON, default=dict, nullable=False
    )

    pasta: Mapped[str] = mapped_column(String(400), nullable=False)
    data_yaml: Mapped[str] = mapped_column(String(400), nullable=False)
    hash_conteudo: Mapped[str] = mapped_column(String(64), nullable=False)
    # Texto pronto em pt-BR para a secao de limitacoes da monografia (§6.4).
    limitacoes_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    observacao: Mapped[str | None] = mapped_column(Text, nullable=True)
    criado_por: Mapped[int | None] = mapped_column(Integer, nullable=True)

    projeto: Mapped[Projeto] = relationship()
    imagens: Mapped[list[DatasetImagem]] = relationship(
        back_populates="dataset", cascade="all, delete-orphan"
    )


class DatasetImagem(Base):
    """Qual imagem caiu em qual particao desta versao."""

    __tablename__ = "dataset_imagens"

    dataset_id: Mapped[int] = mapped_column(ForeignKey("datasets.id"), primary_key=True, index=True)
    imagem_id: Mapped[int] = mapped_column(ForeignKey("imagens.id"), primary_key=True)
    particao: Mapped[Particao] = mapped_column(
        Enum(Particao, native_enum=False, length=10), nullable=False
    )

    dataset: Mapped[Dataset] = relationship(back_populates="imagens")
    imagem: Mapped[Imagem] = relationship()
