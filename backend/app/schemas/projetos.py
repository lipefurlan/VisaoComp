from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class ProjetoEntrada(BaseModel):
    nome: str = Field(min_length=1, max_length=120)
    descricao: str | None = None


class ClasseSaida(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    class_id: int
    nome: str
    cor: str
    eh_defeito: bool


class ProjetoSaida(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    nome: str
    slug: str
    descricao: str | None
    conf_padrao: float
    modelo_ativo_id: int | None
    criado_em: datetime


class ProjetoDetalhe(ProjetoSaida):
    classes: list[ClasseSaida]
    total_imagens: int
    total_sessoes: int


class SessaoSaida(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    nome: str
    origem: str
    local: str | None
    iluminacao: str | None
    capturado_em: datetime | None
    total_imagens: int


class CaixaSaida(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    classe_id: int
    xc: float
    yc: float
    w: float
    h: float
    origem: str


class ImagemSaida(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    sessao_id: int
    nome_original: str
    largura: int
    altura: int
    status: str
    sem_objetos: bool
    capturado_em: datetime | None
    total_caixas: int
    arquivo: str
    thumb: str


class PaginaImagens(BaseModel):
    total: int
    pagina: int
    por_pagina: int
    itens: list[ImagemSaida]
    # Ticket para as URLs de `<img>` desta pagina (§8); nao serve para chamar a API.
    ticket: str


class ImportarEntrada(BaseModel):
    caminho: str = Field(description="Pasta local sob IMPORT_ROOTS ou arquivo .zip")
    nome_sessao_unica: str | None = Field(
        default=None,
        description="Se vier, tudo cai numa sessao so; senao as sessoes vem do gap de 3 min",
    )


class RelatorioImportacao(BaseModel):
    importadas: int
    duplicadas: int
    sem_rotulo: int
    caixas: int
    caixas_por_classe: dict[str, int]
    sessoes_criadas: list[str]
    classes_criadas: list[str]
    txt_invalidos: list[str]
    ilegiveis: list[str]


class MetaCaptura(BaseModel):
    """Uma meta do guia com o estado real ao lado - texto solto ninguem le."""

    chave: str
    rotulo: str
    porque: str
    alvo: int
    atual: int
    atingida: bool


class ResumoCaptura(BaseModel):
    total_imagens: int
    total_sessoes: int
    # Cenas, nao sessoes: 4 blocos do mesmo minuto sao 1 cena (§6.2).
    cenas_distintas: int
    imagens_por_sessao: dict[str, int]
    caixas_por_classe: dict[str, int]
    sem_rotulo: int
    metas: list[MetaCaptura]
    alertas: list[str]
