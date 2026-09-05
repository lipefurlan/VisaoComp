"""Hash de senha (argon2) e token de acesso (JWT HS256, 8 h) - §16."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

import jwt
from pwdlib import PasswordHash

from app.config import obter_config

_hasher = PasswordHash.recommended()
ALGORITMO = "HS256"


def gerar_hash_senha(senha: str) -> str:
    return _hasher.hash(senha)


def conferir_senha(senha: str, hash_armazenado: str) -> bool:
    try:
        return _hasher.verify(senha, hash_armazenado)
    except Exception:
        return False


def criar_token_acesso(
    *, usuario_id: int, empresa_id: int, perfil: str, escopo: str = "app"
) -> str:
    cfg = obter_config()
    agora = datetime.now(UTC)
    payload = {
        "sub": str(usuario_id),
        "empresa_id": empresa_id,
        "perfil": perfil,
        "escopo": escopo,
        "iat": agora,
        "exp": agora + timedelta(hours=cfg.ACCESS_TOKEN_HOURS),
    }
    return jwt.encode(payload, cfg.SECRET_KEY, algorithm=ALGORITMO)


def ler_token_acesso(token: str) -> dict[str, Any]:
    """Levanta `jwt.PyJWTError` se invalido ou expirado."""
    cfg = obter_config()
    return jwt.decode(token, cfg.SECRET_KEY, algorithms=[ALGORITMO])
