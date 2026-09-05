from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.dataset import ModoSplit


class SplitEntrada(BaseModel):
    modo: ModoSplit = ModoSplit.por_sessao
    proporcao_treino: float = Field(default=0.8, gt=0.0, lt=1.0)
    seed: int = 0
    incluir_sem_rotulo: bool = False
    sessoes_val: list[int] | None = None
    sessoes_teste: list[int] | None = Field(
        default=None, description="Particao congelada: avaliar nela exige confirmacao"
    )


class DatasetEntrada(SplitEntrada):
    nome: str | None = None


class PreviaSaida(BaseModel):
    modo: str
    contagem: dict[str, int]
    caixas_por_classe: dict[str, dict[str, int]]
    sessoes_por_particao: dict[str, list[str]]
    sessoes_distintas: int
    limitacoes: list[str]
    seed_usada: int | None


class DatasetSaida(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    versao: int
    nome: str
    modo: str
    proporcao_treino: float
    seed: int | None
    incluir_sem_rotulo: bool
    n_treino: int
    n_val: int
    n_teste: int
    caixas_por_classe_json: dict[str, int]
    pasta: str
    data_yaml: str
    hash_conteudo: str
    limitacoes_json: list[str]
    criado_em: datetime


class RigorSaida(BaseModel):
    """Painel de rigor (§6.4): o que a monografia precisa admitir sobre o dataset."""

    n_por_particao: dict[str, int]
    caixas_por_classe: dict[str, int]
    sessoes_distintas: int
    tem_teste: bool
    limitacoes: list[str]
