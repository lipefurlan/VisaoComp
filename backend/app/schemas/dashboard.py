from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict


class SerieDia(BaseModel):
    dia: str
    pecas: int
    nao_conformes: int


class DashboardSaida(BaseModel):
    dias: int
    total_sessoes: int
    total_pecas: int
    total_nc: int
    # Taxa, nao so o absoluto: turnos de volumes diferentes nao se comparam
    # por contagem bruta.
    taxa_nc_pct: float
    total_indeterminadas: int
    pareto_classes: dict[str, int]
    serie: list[SerieDia]
    sinais_emitidos: int
    sinais_falhos: int
    latencia_p95_pior_ms: float | None
    meta_latencia_ms: int | None
    fps_min: float | None


class SessaoResumo(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    projeto_id: int
    linha_id: int | None
    modo: str
    origem: str
    status: str
    iniciada_em: datetime
    encerrada_em: datetime | None
    total_pecas: int
    total_nc: int
    total_indeterminadas: int
    por_classe_json: dict[str, int]
    fps_medio: float | None
    latencia_decisao_p50_ms: float | None
    latencia_decisao_p95_ms: float | None
    sinais_emitidos: int
    sinais_falhos: int
