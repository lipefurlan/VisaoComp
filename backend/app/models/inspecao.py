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
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, CriadoEmMixin

if TYPE_CHECKING:
    from app.models.linha import Linha


class TipoCamera(enum.StrEnum):
    usb = "usb"
    rtsp = "rtsp"
    arquivo = "arquivo"


class ModoInspecao(enum.StrEnum):
    teste = "teste"
    linha = "linha"


class OrigemInspecao(enum.StrEnum):
    real = "real"
    # O seed marca as sessoes de demonstracao para o dashboard poder escondê-las.
    # O DETEKTA misturava dado simulado com real e ninguem sabia qual era qual.
    demo = "demo"
    importado = "importado"


class StatusInspecao(enum.StrEnum):
    ativa = "ativa"
    pausada = "pausada"
    encerrada = "encerrada"
    erro = "erro"


class TipoSaida(enum.StrEnum):
    lampada = "lampada"
    webhook = "webhook"
    serial = "serial"


class Camera(Base, CriadoEmMixin):
    __tablename__ = "cameras"

    id: Mapped[int] = mapped_column(primary_key=True)
    empresa_id: Mapped[int] = mapped_column(ForeignKey("empresas.id"), nullable=False, index=True)
    linha_id: Mapped[int | None] = mapped_column(ForeignKey("linhas.id"), nullable=True)
    nome: Mapped[str] = mapped_column(String(120), nullable=False)
    tipo: Mapped[TipoCamera] = mapped_column(
        Enum(TipoCamera, native_enum=False, length=10), nullable=False
    )
    # Indice USB, URL RTSP, ou caminho RELATIVO a storage/<empresa>/videos/.
    # Nunca caminho arbitrario do host: seria leitura de disco por parametro (§16).
    fonte: Mapped[str] = mapped_column(String(400), nullable=False)
    largura: Mapped[int] = mapped_column(Integer, default=1280, nullable=False)
    altura: Mapped[int] = mapped_column(Integer, default=720, nullable=False)
    fps_alvo: Mapped[int] = mapped_column(Integer, default=30, nullable=False)
    loop: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    # "Testar captura" grava aqui. O run_demo.ps1 exige teste recente antes da banca.
    testada_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    ultimo_teste_ok: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    ativo: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    linha: Mapped[Linha | None] = relationship()


class SessaoInspecao(Base):
    """Uma corrida de inspecao: da abertura ao encerramento (§6.8)."""

    __tablename__ = "sessoes_inspecao"

    id: Mapped[int] = mapped_column(primary_key=True)
    empresa_id: Mapped[int] = mapped_column(ForeignKey("empresas.id"), nullable=False, index=True)
    projeto_id: Mapped[int] = mapped_column(ForeignKey("projetos.id"), nullable=False, index=True)
    modelo_id: Mapped[int | None] = mapped_column(ForeignKey("modelos.id"), nullable=True)
    camera_id: Mapped[int | None] = mapped_column(ForeignKey("cameras.id"), nullable=True)
    linha_id: Mapped[int | None] = mapped_column(ForeignKey("linhas.id"), nullable=True)
    turno: Mapped[str | None] = mapped_column(String(40), nullable=True)
    operador_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    modo: Mapped[ModoInspecao] = mapped_column(
        Enum(ModoInspecao, native_enum=False, length=10),
        default=ModoInspecao.linha,
        nullable=False,
    )
    origem: Mapped[OrigemInspecao] = mapped_column(
        Enum(OrigemInspecao, native_enum=False, length=12),
        default=OrigemInspecao.real,
        nullable=False,
        index=True,
    )

    conf_operacao: Mapped[float] = mapped_column(Float, default=0.50, nullable=False)
    conf_tracker: Mapped[float] = mapped_column(Float, default=0.10, nullable=False)
    frames_confirmacao: Mapped[int] = mapped_column(Integer, default=5, nullable=False)
    t_confirmacao_ms: Mapped[int] = mapped_column(Integer, default=200, nullable=False)
    fracao_nc_min: Mapped[float] = mapped_column(Float, default=0.40, nullable=False)
    dispositivo: Mapped[str] = mapped_column(String(10), default="0", nullable=False)

    iniciada_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    encerrada_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    total_pecas: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_nc: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_indeterminadas: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    por_classe_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    fps_medio: Mapped[float | None] = mapped_column(Float, nullable=True)
    fps_min: Mapped[float | None] = mapped_column(Float, nullable=True)
    # Duas latencias por evento, agregadas aqui (§11). A de decisao e a que o
    # dashboard, a meta da linha e a monografia usam.
    latencia_decisao_p50_ms: Mapped[float | None] = mapped_column(Float, nullable=True)
    latencia_decisao_p95_ms: Mapped[float | None] = mapped_column(Float, nullable=True)
    latencia_frame_p50_ms: Mapped[float | None] = mapped_column(Float, nullable=True)
    sinais_emitidos: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    sinais_falhos: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    status: Mapped[StatusInspecao] = mapped_column(
        Enum(StatusInspecao, native_enum=False, length=12),
        default=StatusInspecao.ativa,
        nullable=False,
        index=True,
    )

    eventos: Mapped[list[Evento]] = relationship(
        back_populates="sessao", cascade="all, delete-orphan"
    )


class Evento(Base):
    """Uma peca fechada. UUID gerado no worker: a gravacao e idempotente."""

    __tablename__ = "eventos"

    uuid: Mapped[str] = mapped_column(String(36), primary_key=True)
    sessao_id: Mapped[int] = mapped_column(
        ForeignKey("sessoes_inspecao.id"), nullable=False, index=True
    )
    track_id: Mapped[int] = mapped_column(Integer, nullable=False)
    classe_final_id: Mapped[int | None] = mapped_column(ForeignKey("classes.id"), nullable=True)
    classe_nome: Mapped[str | None] = mapped_column(String(80), nullable=True)
    # Deriva do veredito, NUNCA do nome da classe (§7, invariante 5).
    nao_conforme: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    veredito: Mapped[str] = mapped_column(String(16), nullable=False)

    conf_max_nc: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    conf_max_geral: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    conf_media: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    fracao_nc: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    frames: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    bbox_json: Mapped[list[float]] = mapped_column(JSON, default=list, nullable=False)
    crop: Mapped[str | None] = mapped_column(String(400), nullable=True)
    frame_full: Mapped[str | None] = mapped_column(String(400), nullable=True)

    primeiro_ts: Mapped[float | None] = mapped_column(Float, nullable=True)
    t_captura: Mapped[float | None] = mapped_column(Float, nullable=True)
    t_inferencia: Mapped[float | None] = mapped_column(Float, nullable=True)
    t_decisao: Mapped[float | None] = mapped_column(Float, nullable=True)
    t_sinal: Mapped[float | None] = mapped_column(Float, nullable=True)
    latencia_frame_ms: Mapped[float | None] = mapped_column(Float, nullable=True)
    latencia_decisao_ms: Mapped[float | None] = mapped_column(Float, nullable=True)

    ts: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    turno: Mapped[str | None] = mapped_column(String(40), nullable=True)
    sinal_enviado: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    imagem_id: Mapped[int | None] = mapped_column(ForeignKey("imagens.id"), nullable=True)

    sessao: Mapped[SessaoInspecao] = relationship(back_populates="eventos")


class RegraSaida(Base, CriadoEmMixin):
    """Sinal de saida no-code: "quando X, faca Y" (§6.8, §3.2)."""

    __tablename__ = "regras_saida"

    id: Mapped[int] = mapped_column(primary_key=True)
    projeto_id: Mapped[int] = mapped_column(ForeignKey("projetos.id"), nullable=False, index=True)
    # Nulo = vale para todas as linhas.
    linha_id: Mapped[int | None] = mapped_column(ForeignKey("linhas.id"), nullable=True)
    nome: Mapped[str] = mapped_column(String(120), nullable=False)
    # Vazio = qualquer classe de defeito.
    classes_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    conf_min: Mapped[float] = mapped_column(Float, default=0.50, nullable=False)
    frames_min: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    cooldown_ms: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    atraso_ms: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    pulso_ms: Mapped[int] = mapped_column(Integer, default=2000, nullable=False)
    tipo: Mapped[TipoSaida] = mapped_column(
        Enum(TipoSaida, native_enum=False, length=10), nullable=False
    )
    # Porta serial, URL do webhook. O SEGREDO do webhook fica no .env, nunca aqui.
    params_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    estado_seguro_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    ativo: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class LogSaida(Base):
    """Cada disparo, com a latencia medida. E a evidencia do tempo de resposta."""

    __tablename__ = "logs_saida"

    id: Mapped[int] = mapped_column(primary_key=True)
    regra_id: Mapped[int] = mapped_column(ForeignKey("regras_saida.id"), nullable=False, index=True)
    evento_uuid: Mapped[str | None] = mapped_column(ForeignKey("eventos.uuid"), nullable=True)
    ts: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    t_sinal: Mapped[float | None] = mapped_column(Float, nullable=True)
    latencia_ms: Mapped[float | None] = mapped_column(Float, nullable=True)
    sucesso: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    ack: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    resposta: Mapped[str | None] = mapped_column(Text, nullable=True)
    tentativas: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    teste: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
