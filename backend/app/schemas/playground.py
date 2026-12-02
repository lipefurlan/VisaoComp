from __future__ import annotations

from datetime import datetime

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


class ConviteSaida(BaseModel):
    """Convite curto para a tela do celular (ADR-008)."""

    projeto_id: int
    ticket: str
    expira_em_s: int
    caminho: str


class ClasseDoConvite(BaseModel):
    nome: str
    cor: str
    eh_defeito: bool


class ContextoConvite(BaseModel):
    """O minimo que a tela do celular precisa saber sem estar autenticada.

    Nao devolve contagem de imagens, sessoes, metricas nem qualquer numero do
    projeto: um convite serve para apontar a camera, nao para conhecer a base.
    """

    projeto_id: int
    projeto_nome: str
    modelo: str | None
    modelo_versao: int | None
    classes: list[ClasseDoConvite]
    # Confianca minima do projeto. A tela do celular usava 0,35 fixo - um chute
    # meu, e MENOR que o proprio ajuste do projeto, o que fazia aparecer caixa
    # que o resto do sistema ja descartaria.
    conf_padrao: float
    # Vitrine publica do projeto, se configurada. A tela do celular usa como
    # caminho de volta: sem menu e sem login, sair de la e um beco sem saida.
    site_publico: str | None = None


class PonteSaida(BaseModel):
    """Estado da janela do QR fixo (`/api/ponte`) de um projeto."""

    projeto_id: int
    aberta: bool
    aberta_ate: datetime | None
    # Calculado no servidor: o relogio do navegador nao e confiavel para dizer
    # se a banca ainda consegue entrar.
    restam_s: int
    # `SITE_PUBLICO + /banca`: o endereco que vai impresso no slide. Vazio se o
    # site publico nao estiver configurado.
    link_fixo: str | None
