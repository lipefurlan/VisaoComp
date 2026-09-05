from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict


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
