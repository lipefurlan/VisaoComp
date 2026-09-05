from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class PresetSaida(BaseModel):
    chave: str
    rotulo: str
    descricao: str
    modelo_base: str
    epochs: int
    batch: int
    vram_min_gb: float
    cabe_agora: bool


class TreinoEntrada(BaseModel):
    dataset_id: int
    preset: str = "padrao"
    nome: str | None = None
    grupo_experimento: str | None = None
    epochs: int | None = Field(default=None, ge=1, le=500)
    batch: int | None = Field(default=None, ge=1, le=64)
    patience: int = 25
    seed: int = 0
    device: str | None = Field(default=None, description="'0' para GPU, 'cpu' para contingencia")
    agendar_para: datetime | None = Field(
        default=None, description="Runs de madrugada nao disputam a GPU com a demo"
    )


class TreinoEpocaSaida(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    epoca: int
    train_box: float | None
    train_cls: float | None
    train_dfl: float | None
    precision: float | None
    recall: float | None
    map50: float | None
    map50_95: float | None
    fitness: float | None


class TreinoSaida(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    nome: str
    dataset_id: int | None
    grupo_experimento: str | None
    status: str
    origem: str
    modelo_base: str
    epochs: int
    imgsz: int
    batch: int
    seed: int
    device: str
    comando_equivalente: str | None
    epoca_atual: int
    melhor_epoca: int | None
    metricas_json: dict[str, Any]
    versoes_json: dict[str, Any]
    tempo_total_s: float | None
    erro: str | None
    criado_em: datetime
    iniciado_em: datetime | None
    finalizado_em: datetime | None
