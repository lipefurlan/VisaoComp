from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.inspecao import TipoCamera


class CameraEntrada(BaseModel):
    nome: str = Field(min_length=1, max_length=120)
    tipo: TipoCamera
    # USB: indice. Arquivo: nome relativo a storage/<empresa>/videos/ (§16).
    fonte: str
    linha_id: int | None = None
    largura: int = 1280
    altura: int = 720
    fps_alvo: int = Field(default=30, ge=1, le=120)
    loop: bool = False


class CameraSaida(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    nome: str
    tipo: str
    fonte: str
    linha_id: int | None
    largura: int
    altura: int
    fps_alvo: int
    loop: bool
    testada_em: datetime | None
    ultimo_teste_ok: bool | None
    ativo: bool


class InspecaoEntrada(BaseModel):
    # Obrigatorio, a menos que `navegador` seja verdadeiro.
    camera_id: int | None = None
    # A camera do computador de quem acessa: os quadros chegam por
    # POST /inspecoes/{id}/quadro, e nao de uma camera ligada no servidor.
    navegador: bool = False
    modo: str = "linha"
    # Só aceito de admin/supervisor em modo=teste; a API ignora vindo de operador.
    modelo_id: int | None = None
    device: str | None = None


class InspecaoSaida(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    projeto_id: int
    modelo_id: int | None
    camera_id: int | None
    linha_id: int | None
    modo: str
    origem: str
    status: str
    conf_operacao: float
    iniciada_em: datetime
    encerrada_em: datetime | None
    total_pecas: int
    total_nc: int
    total_indeterminadas: int
    por_classe_json: dict[str, int]
    fps_medio: float | None
    fps_min: float | None
    latencia_decisao_p50_ms: float | None
    latencia_decisao_p95_ms: float | None
    latencia_frame_p50_ms: float | None
    sinais_emitidos: int
    sinais_falhos: int


class EventoSaida(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    uuid: str
    track_id: int
    classe_nome: str | None
    nao_conforme: bool
    veredito: str
    conf_max_nc: float
    fracao_nc: float
    frames: int
    crop: str | None
    latencia_decisao_ms: float | None
    latencia_frame_ms: float | None
    sinal_enviado: bool
    ts: datetime


class RegraEntrada(BaseModel):
    nome: str = Field(min_length=1, max_length=120)
    tipo: str = Field(description="lampada | webhook")
    # Vazio = qualquer classe de defeito.
    classes: list[str] = Field(default_factory=list)
    conf_min: float = 0.50
    frames_min: int = 1
    cooldown_ms: int = 0
    atraso_ms: int = 0
    pulso_ms: int = 2000
    linha_id: int | None = None
    # URL do webhook, porta serial. O SEGREDO nunca vem por aqui (§16).
    params: dict = Field(default_factory=dict)


class RegraSaida(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    nome: str
    tipo: str
    classes_json: list[str]
    conf_min: float
    frames_min: int
    cooldown_ms: int
    atraso_ms: int
    pulso_ms: int
    linha_id: int | None
    params_json: dict
    ativo: bool
