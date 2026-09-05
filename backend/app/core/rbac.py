"""Autenticacao do request e controle de perfil (§4, §16).

Toda consulta de dominio filtra `empresa_id` do token - nunca um `empresa_id` do corpo.
"""

from __future__ import annotations

from collections.abc import Callable

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.security import ler_token_acesso
from app.db import obter_sessao
from app.models.usuario import Perfil, Usuario

esquema_bearer = HTTPBearer(auto_error=False)

NAO_AUTORIZADO = HTTPException(
    status_code=status.HTTP_401_UNAUTHORIZED,
    detail="Credenciais invalidas ou expiradas",
    headers={"WWW-Authenticate": "Bearer"},
)


def usuario_atual(
    credencial: HTTPAuthorizationCredentials | None = Depends(esquema_bearer),
    sessao: Session = Depends(obter_sessao),
) -> Usuario:
    if credencial is None:
        raise NAO_AUTORIZADO
    try:
        dados = ler_token_acesso(credencial.credentials)
    except jwt.PyJWTError as exc:
        raise NAO_AUTORIZADO from exc

    usuario = sessao.get(Usuario, int(dados["sub"]))
    if usuario is None or not usuario.ativo:
        raise NAO_AUTORIZADO
    if usuario.empresa_id != dados.get("empresa_id"):
        raise NAO_AUTORIZADO
    if not usuario.empresa.ativo:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Empresa inativa")
    return usuario


def exigir_perfis(*perfis: Perfil | str) -> Callable[[Usuario], Usuario]:
    """`Depends(exigir_perfis("admin", "supervisor"))`."""
    permitidos = {p.value if isinstance(p, Perfil) else p for p in perfis}

    def _verificar(usuario: Usuario = Depends(usuario_atual)) -> Usuario:
        if usuario.perfil.value not in permitidos:
            raise HTTPException(
                status.HTTP_403_FORBIDDEN,
                f"Requer perfil: {', '.join(sorted(permitidos))}",
            )
        return usuario

    return _verificar
