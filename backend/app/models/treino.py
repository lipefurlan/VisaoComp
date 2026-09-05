from __future__ import annotations

import enum
from datetime import datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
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
    from app.models.dataset import Dataset
    from app.models.projeto import Projeto


class StatusTreino(enum.StrEnum):
    na_fila = "na_fila"
    executando = "executando"
    concluido = "concluido"
    cancelado = "cancelado"
    falhou = "falhou"
    importado = "importado"


class OrigemTreino(enum.StrEnum):
    local = "local"
    colab = "colab"


class Treino(Base, CriadoEmMixin):
    """Um run de treino (§7, §10).

    `pid_create_time` existe porque o Windows reusa PID: sem ele, um treino
    morto vira "executando" eterno assim que outro processo herda o numero.
    """

    __tablename__ = "treinos"
    __table_args__ = (UniqueConstraint("projeto_id", "nome", name="uq_treino_nome"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    projeto_id: Mapped[int] = mapped_column(ForeignKey("projetos.id"), nullable=False, index=True)
    dataset_id: Mapped[int | None] = mapped_column(ForeignKey("datasets.id"), nullable=True)
    nome: Mapped[str] = mapped_column(String(120), nullable=False)
    grupo_experimento: Mapped[str | None] = mapped_column(String(80), nullable=True, index=True)

    status: Mapped[StatusTreino] = mapped_column(
        Enum(StatusTreino, native_enum=False, length=20),
        default=StatusTreino.na_fila,
        nullable=False,
        index=True,
    )
    origem: Mapped[OrigemTreino] = mapped_column(
        Enum(OrigemTreino, native_enum=False, length=10),
        default=OrigemTreino.local,
        nullable=False,
    )

    modelo_base: Mapped[str] = mapped_column(String(40), default="yolo11n.pt", nullable=False)
    pesos_iniciais: Mapped[str] = mapped_column(String(400), default="yolo11n.pt", nullable=False)
    epochs: Mapped[int] = mapped_column(Integer, default=60, nullable=False)
    imgsz: Mapped[int] = mapped_column(Integer, default=640, nullable=False)
    batch: Mapped[int] = mapped_column(Integer, default=16, nullable=False)
    patience: Mapped[int] = mapped_column(Integer, default=25, nullable=False)
    seed: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    device: Mapped[str] = mapped_column(String(10), default="0", nullable=False)
    params_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    # Gravado e exibido: e a linha que a monografia cita como o comando do experimento.
    comando_equivalente: Mapped[str | None] = mapped_column(Text, nullable=True)

    pid: Mapped[int | None] = mapped_column(Integer, nullable=True)
    pid_create_time: Mapped[float | None] = mapped_column(Float, nullable=True)
    pasta: Mapped[str] = mapped_column(String(400), nullable=False)

    epoca_atual: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    # Sempre do epochs.jsonl/results.csv, NUNCA do checkpoint: o strip_optimizer
    # roda antes do on_train_end e grava epoch=-1 (§7, invariante 7).
    melhor_epoca: Mapped[int | None] = mapped_column(Integer, nullable=True)
    metricas_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    versoes_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    tempo_total_s: Mapped[float | None] = mapped_column(Float, nullable=True)
    erro: Mapped[str | None] = mapped_column(Text, nullable=True)

    agendar_para: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    criado_por: Mapped[int | None] = mapped_column(Integer, nullable=True)
    iniciado_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    finalizado_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    projeto: Mapped[Projeto] = relationship()
    dataset: Mapped[Dataset | None] = relationship()
    epocas: Mapped[list[TreinoEpoca]] = relationship(
        back_populates="treino", cascade="all, delete-orphan", order_by="TreinoEpoca.epoca"
    )


class TreinoEpoca(Base):
    """Uma linha de `epochs.jsonl`.

    `final_eval` entra na chave unica porque o Ultralytics dispara
    `on_fit_epoch_end` DE NOVO ao validar o best.pt no fim: sem ela, a segunda
    passagem sobrescreveria a metrica real da epoca.
    """

    __tablename__ = "treino_epocas"
    __table_args__ = (UniqueConstraint("treino_id", "epoca", "final_eval", name="uq_epoca"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    treino_id: Mapped[int] = mapped_column(ForeignKey("treinos.id"), nullable=False, index=True)
    epoca: Mapped[int] = mapped_column(Integer, nullable=False)
    final_eval: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    train_box: Mapped[float | None] = mapped_column(Float, nullable=True)
    train_cls: Mapped[float | None] = mapped_column(Float, nullable=True)
    train_dfl: Mapped[float | None] = mapped_column(Float, nullable=True)
    val_box: Mapped[float | None] = mapped_column(Float, nullable=True)
    val_cls: Mapped[float | None] = mapped_column(Float, nullable=True)
    val_dfl: Mapped[float | None] = mapped_column(Float, nullable=True)
    precision: Mapped[float | None] = mapped_column(Float, nullable=True)
    recall: Mapped[float | None] = mapped_column(Float, nullable=True)
    map50: Mapped[float | None] = mapped_column(Float, nullable=True)
    map50_95: Mapped[float | None] = mapped_column(Float, nullable=True)
    fitness: Mapped[float | None] = mapped_column(Float, nullable=True)
    lr: Mapped[float | None] = mapped_column(Float, nullable=True)
    tempo_s: Mapped[float | None] = mapped_column(Float, nullable=True)

    treino: Mapped[Treino] = relationship(back_populates="epocas")
