from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class PromoverEntrada(BaseModel):
    treino_id: int
    nome: str | None = None
    ativar: bool = False
    motivo: str | None = None


class AtivarEntrada(BaseModel):
    motivo: str | None = Field(default=None, description="Fica no historico de implantacao")


class AvaliacaoEntrada(BaseModel):
    dataset_id: int
    particao: str = "val"
    conf: float = 0.001
    iou: float = 0.7
    device: str | None = None
    confirmar_teste: bool = Field(
        default=False,
        description="Obrigatorio para avaliar na particao congelada de teste",
    )


class ModeloSaida(BaseModel):
    model_config = ConfigDict(from_attributes=True, extra="ignore")

    id: int
    versao: int
    nome: str
    treino_id: int | None
    arquivo: str
    tamanho_bytes: int
    sha256: str
    nomes_json: dict[str, Any]
    framework_versao: str | None
    metricas_json: dict[str, Any]
    origem: str
    criado_em: datetime
    oculto: bool = False
    ativo: bool = False


class ImplantacaoSaida(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    modelo_id: int
    modelo_anterior_id: int | None
    usuario_id: int | None
    motivo: str | None
    inicio: datetime
    fim: datetime | None


class AvaliacaoSaida(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    modelo_id: int
    dataset_id: int
    particao: str
    conf: float
    iou: float
    metricas_json: dict[str, Any]
    por_classe_json: dict[str, Any]
    velocidade_json: dict[str, Any]
    conf_sugerida: float | None
    # O campo mais importante: marca o numero que NAO pode ser citado.
    contaminado: bool
    rigor_json: list[str]
    criado_em: datetime
