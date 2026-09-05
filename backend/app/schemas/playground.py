from __future__ import annotations

from pydantic import BaseModel


class DeteccaoSaida(BaseModel):
    classe: str
    # Vem do cadastro do projeto, nunca do nome que o modelo usa (§7, inv. 5).
    eh_defeito: bool
    conf: float
    x1: float
    y1: float
    x2: float
    y2: float


class PredicaoSaida(BaseModel):
    modelo: str
    modelo_versao: int
    device: str
    conf: float
    largura: int
    altura: int
    tempo_ms: float
    deteccoes: list[DeteccaoSaida]
