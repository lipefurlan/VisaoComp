from __future__ import annotations

from pydantic import BaseModel, Field


class ClasseEntrada(BaseModel):
    nome: str = Field(min_length=1, max_length=80)
    cor: str | None = Field(default=None, pattern=r"^#[0-9A-Fa-f]{6}$")
    eh_defeito: bool = False


class CaixaEntrada(BaseModel):
    classe_id: int
    x1: float
    y1: float
    x2: float
    y2: float


class AnotacoesEntrada(BaseModel):
    caixas: list[CaixaEntrada] = Field(default_factory=list)
    sem_objetos: bool = False
    normalizadas: bool = Field(default=False, description="True se as coordenadas ja vem em [0,1]")


class CaixaSaida(BaseModel):
    id: int
    classe_id: int
    x1: float
    y1: float
    x2: float
    y2: float
    origem: str
    conf: float | None


class AnotacoesSaida(BaseModel):
    imagem_id: int
    largura: int
    altura: int
    status: str
    sem_objetos: bool
    caixas: list[CaixaSaida]
