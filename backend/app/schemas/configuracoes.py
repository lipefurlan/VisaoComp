"""Cadastros da tela de Configuracoes (§6.10).

A API de camera e regra ja existia desde a F5, mas sem tela: linha, usuario e
licenca nao tinham nem rota. Sem elas a plataforma so funciona com o que o seed
criou - e a tela de Inspecao chega a dizer "Cadastre uma camera" sem existir
onde fazer isso.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.models.usuario import Perfil

# ---- linhas ------------------------------------------------------------


class LinhaEntrada(BaseModel):
    nome: str = Field(min_length=1, max_length=120)
    # O dashboard compara a latencia medida contra esta meta (§6.9).
    meta_latencia_ms: int = Field(default=500, ge=50, le=60_000)
    custo_unitario_nc: float | None = Field(default=None, ge=0)
    limite_taxa_nc_pct: float | None = Field(default=None, ge=0, le=100)
    turnos_json: list[dict[str, Any]] = Field(default_factory=list)


class LinhaAtualizacao(BaseModel):
    """Todos opcionais: PATCH parcial, para a tela nao precisar reenviar tudo."""

    nome: str | None = Field(default=None, min_length=1, max_length=120)
    meta_latencia_ms: int | None = Field(default=None, ge=50, le=60_000)
    custo_unitario_nc: float | None = Field(default=None, ge=0)
    limite_taxa_nc_pct: float | None = Field(default=None, ge=0, le=100)
    turnos_json: list[dict[str, Any]] | None = None
    ativo: bool | None = None


class LinhaSaida(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    nome: str
    meta_latencia_ms: int
    custo_unitario_nc: float | None
    limite_taxa_nc_pct: float | None
    turnos_json: list[dict[str, Any]]
    ativo: bool


# ---- usuarios ----------------------------------------------------------


class UsuarioEntrada(BaseModel):
    nome: str = Field(min_length=1, max_length=120)
    # `str`, nao `EmailStr`: o dominio `.local` de rede interna e valido aqui e
    # o EmailStr recusa. A unicidade e do banco.
    email: str = Field(min_length=3, max_length=160)
    senha: str = Field(min_length=8, max_length=128)
    perfil: Perfil


class UsuarioAtualizacao(BaseModel):
    nome: str | None = Field(default=None, min_length=1, max_length=120)
    perfil: Perfil | None = None
    ativo: bool | None = None
    # Trocar senha pela mesma rota; nunca devolvida em lugar nenhum.
    senha: str | None = Field(default=None, min_length=8, max_length=128)


class UsuarioDetalhe(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    nome: str
    email: str
    perfil: Perfil
    ativo: bool
    ultimo_login: datetime | None
    criado_em: datetime


# ---- licenca -----------------------------------------------------------


class LicencaEntrada(BaseModel):
    chave: str = Field(min_length=20, description="JWT EdDSA emitido pelo fornecedor")


class LicencaDetalhe(BaseModel):
    """Estado da licenca vigente. Nunca devolve a chave inteira."""

    instalada: bool
    empresa: str | None = None
    plano: str | None = None
    jti: str | None = None
    emitida_em: datetime | None = None
    expira_em: datetime | None = None
    dias_restantes: int | None = None
    em_carencia: bool = False
    max_cameras: int | None = None
    max_projetos: int | None = None
    # Preenchido quando a chave instalada nao passa na verificacao: e isso que a
    # tela mostra em vez de um erro generico.
    problema: str | None = None


# ---- atualizacoes de camera e regra ------------------------------------


class CameraAtualizacao(BaseModel):
    nome: str | None = Field(default=None, min_length=1, max_length=120)
    fonte: str | None = None
    linha_id: int | None = None
    largura: int | None = Field(default=None, ge=160, le=7680)
    altura: int | None = Field(default=None, ge=120, le=4320)
    fps_alvo: int | None = Field(default=None, ge=1, le=120)
    loop: bool | None = None
    ativo: bool | None = None


class RegraAtualizacao(BaseModel):
    nome: str | None = Field(default=None, min_length=1, max_length=120)
    linha_id: int | None = None
    classes_json: list[str] | None = None
    conf_min: float | None = Field(default=None, ge=0, le=1)
    frames_min: int | None = Field(default=None, ge=1, le=100)
    cooldown_ms: int | None = Field(default=None, ge=0, le=600_000)
    atraso_ms: int | None = Field(default=None, ge=0, le=600_000)
    pulso_ms: int | None = Field(default=None, ge=0, le=600_000)
    params_json: dict[str, Any] | None = None
    ativo: bool | None = None
