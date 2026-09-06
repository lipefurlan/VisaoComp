from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class LoginEntrada(BaseModel):
    # `str` e nao `EmailStr`: credencial malformada deve devolver 401 como
    # qualquer outra, sem 422 revelando ao atacante que o formato foi lido.
    email: str
    senha: str


class UsuarioSaida(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    nome: str
    email: str
    perfil: str
    empresa_id: int


class LicencaSaida(BaseModel):
    plano: str
    expira_em: datetime
    dias_restantes: int
    em_carencia: bool


class LoginSaida(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expira_em_horas: int
    usuario: UsuarioSaida
    licenca: LicencaSaida


class ConviteAcessoSaida(BaseModel):
    """Convite que deixa alguem criar a propria conta na empresa (ADR-011)."""

    empresa_id: int
    ticket: str
    expira_em_s: int
    perfil: str
    caminho: str


class RegistroEntrada(BaseModel):
    convite: str
    empresa_id: int
    nome: str = Field(min_length=1, max_length=120)
    # `str`, nao `EmailStr`: o dominio `.local` de rede interna e valido e o
    # EmailStr recusa. A unicidade e do banco.
    email: str = Field(min_length=3, max_length=160)
    senha: str = Field(min_length=8, max_length=128)
