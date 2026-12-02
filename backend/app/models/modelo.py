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
    from app.models.treino import Treino


class OrigemModelo(enum.StrEnum):
    treino = "treino"
    importado = "importado"


class TipoJob(enum.StrEnum):
    avaliar = "avaliar"
    predizer_lote = "predizer_lote"
    exportar = "exportar"
    sugerir_lote = "sugerir_lote"


class StatusJob(enum.StrEnum):
    na_fila = "na_fila"
    executando = "executando"
    concluido = "concluido"
    falhou = "falhou"
    cancelado = "cancelado"


class Modelo(Base, CriadoEmMixin):
    """Um `best.pt` promovido, com proveniencia (§6.7).

    Todo modelo nasce de `treino <- dataset(split) <- imagens/sessoes`, exceto os
    importados - que entram com `metricas_json` vazio de proposito, porque
    metrica sem split registrado nao vale nada.
    """

    __tablename__ = "modelos"
    __table_args__ = (UniqueConstraint("projeto_id", "versao", name="uq_modelo_versao"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    projeto_id: Mapped[int] = mapped_column(ForeignKey("projetos.id"), nullable=False, index=True)
    treino_id: Mapped[int | None] = mapped_column(ForeignKey("treinos.id"), nullable=True)
    versao: Mapped[int] = mapped_column(Integer, nullable=False)
    nome: Mapped[str] = mapped_column(String(120), nullable=False)

    arquivo: Mapped[str] = mapped_column(String(400), nullable=False)
    arquivo_onnx: Mapped[str | None] = mapped_column(String(400), nullable=True)
    tamanho_bytes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    # sha256 do .pt: e o que a monografia cita para provar qual peso gerou a tabela.
    sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    nomes_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    framework_versao: Mapped[str | None] = mapped_column(String(80), nullable=True)
    metricas_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    origem: Mapped[OrigemModelo] = mapped_column(
        Enum(OrigemModelo, native_enum=False, length=20),
        default=OrigemModelo.treino,
        nullable=False,
    )
    # Ocultar em vez de apagar: o .pt, as avaliacoes, o historico de implantacao
    # e as inspecoes que citam este modelo continuam de pe. So some das listas.
    oculto: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0", nullable=False)

    projeto: Mapped[Projeto] = relationship()
    treino: Mapped[Treino | None] = relationship()
    avaliacoes: Mapped[list[Avaliacao]] = relationship(back_populates="modelo")


class Implantacao(Base):
    """Historico de ativacao (§7, invariante 3): so um modelo ativo por projeto,
    e toda troca deixa rastro com motivo - e o que permite rollback informado."""

    __tablename__ = "implantacoes"

    id: Mapped[int] = mapped_column(primary_key=True)
    projeto_id: Mapped[int] = mapped_column(ForeignKey("projetos.id"), nullable=False, index=True)
    modelo_id: Mapped[int] = mapped_column(ForeignKey("modelos.id"), nullable=False)
    modelo_anterior_id: Mapped[int | None] = mapped_column(ForeignKey("modelos.id"), nullable=True)
    usuario_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    motivo: Mapped[str | None] = mapped_column(Text, nullable=True)
    inicio: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    fim: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class Avaliacao(Base, CriadoEmMixin):
    """`model.val` sobre uma particao (§6.6).

    `contaminado` e o campo mais importante da tabela: marca quando o numero nao
    pode ser citado como resultado - modelo importado sem split registrado, ou
    intersecao de sha256 entre a particao avaliada e o que o modelo viu treinando.
    """

    __tablename__ = "avaliacoes"

    id: Mapped[int] = mapped_column(primary_key=True)
    modelo_id: Mapped[int] = mapped_column(ForeignKey("modelos.id"), nullable=False, index=True)
    dataset_id: Mapped[int] = mapped_column(ForeignKey("datasets.id"), nullable=False)
    particao: Mapped[str] = mapped_column(String(10), default="val", nullable=False)
    conf: Mapped[float] = mapped_column(Float, default=0.001, nullable=False)
    iou: Mapped[float] = mapped_column(Float, default=0.7, nullable=False)

    metricas_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    por_classe_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    matriz_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    velocidade_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    # argmax de F1 sobre as classes `eh_defeito`: o limiar de operacao sugerido.
    conf_sugerida: Mapped[float | None] = mapped_column(Float, nullable=True)
    pasta: Mapped[str | None] = mapped_column(String(400), nullable=True)
    contaminado: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    rigor_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    criado_por: Mapped[int | None] = mapped_column(Integer, nullable=True)

    modelo: Mapped[Modelo] = relationship(back_populates="avaliacoes")
    dataset: Mapped[Dataset] = relationship()


class Job(Base, CriadoEmMixin):
    """Subprocesso que nao e treino (§7). Filtrado por `empresa_id` do token."""

    __tablename__ = "jobs"

    id: Mapped[int] = mapped_column(primary_key=True)
    empresa_id: Mapped[int] = mapped_column(ForeignKey("empresas.id"), nullable=False, index=True)
    projeto_id: Mapped[int] = mapped_column(ForeignKey("projetos.id"), nullable=False, index=True)
    criado_por: Mapped[int | None] = mapped_column(Integer, nullable=True)
    tipo: Mapped[TipoJob] = mapped_column(
        Enum(TipoJob, native_enum=False, length=20), nullable=False
    )
    status: Mapped[StatusJob] = mapped_column(
        Enum(StatusJob, native_enum=False, length=20),
        default=StatusJob.na_fila,
        nullable=False,
        index=True,
    )
    params_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    pasta: Mapped[str] = mapped_column(String(400), nullable=False)
    pid: Mapped[int | None] = mapped_column(Integer, nullable=True)
    pid_create_time: Mapped[float | None] = mapped_column(Float, nullable=True)
    progresso: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    resultado_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    erro: Mapped[str | None] = mapped_column(Text, nullable=True)
    finalizado_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
