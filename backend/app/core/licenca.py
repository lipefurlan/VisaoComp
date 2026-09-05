"""Licenca minima: JWT EdDSA (Ed25519) verificado offline (§16).

A chave privada existe apenas em `.keys/` do fornecedor, fora do repositorio. Nao ha lista
de revogacao no MVP: revogar = emitir com validade curta e reemitir.
"""

from __future__ import annotations

import base64
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

import jwt
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from app.config import obter_config

ALGORITMO = "EdDSA"


class LicencaInvalida(Exception):
    """Assinatura forjada, formato invalido ou validade estourada alem da carencia."""


@dataclass(frozen=True)
class Licenca:
    empresa: str
    plano: str
    jti: str
    emitida_em: datetime
    expira_em: datetime
    modulos: dict[str, Any]
    max_cameras: int | None
    max_projetos: int | None
    em_carencia: bool
    dias_restantes: int

    @property
    def valida(self) -> bool:
        return True  # instanciada apenas quando ja passou pela verificacao


def carregar_chave_publica(publica_b64: str) -> Ed25519PublicKey:
    return Ed25519PublicKey.from_public_bytes(base64.b64decode(publica_b64))


def verificar(
    chave_jwt: str, *, publica_b64: str | None = None, agora: datetime | None = None
) -> Licenca:
    """Verifica assinatura e validade. Aceita ate `LICENSE_CARENCIA_DIAS` apos o `exp`."""
    cfg = obter_config()
    publica_b64 = publica_b64 if publica_b64 is not None else cfg.LICENSE_PUBLIC_KEY
    agora = agora or datetime.now(UTC)

    if not publica_b64:
        raise LicencaInvalida("LICENSE_PUBLIC_KEY nao configurada no .env")

    try:
        publica = carregar_chave_publica(publica_b64)
    except Exception as exc:
        raise LicencaInvalida("LICENSE_PUBLIC_KEY malformada") from exc

    try:
        # A validade e conferida aqui, para poder aplicar a carencia offline.
        dados = jwt.decode(
            chave_jwt,
            publica,
            algorithms=[ALGORITMO],
            options={"verify_exp": False, "require": ["exp", "iat", "jti", "empresa"]},
        )
    except jwt.PyJWTError as exc:
        raise LicencaInvalida(f"assinatura ou formato invalido: {exc}") from exc

    expira_em = datetime.fromtimestamp(dados["exp"], tz=UTC)
    limite = expira_em + timedelta(days=cfg.LICENSE_CARENCIA_DIAS)
    if agora > limite:
        raise LicencaInvalida(f"licenca expirada em {expira_em:%d/%m/%Y}, fora da carencia")

    return Licenca(
        empresa=dados["empresa"],
        plano=dados.get("plano", "completo"),
        jti=dados["jti"],
        emitida_em=datetime.fromtimestamp(dados["iat"], tz=UTC),
        expira_em=expira_em,
        modulos=dados.get("modulos", {}),
        max_cameras=dados.get("max_cameras"),
        max_projetos=dados.get("max_projetos"),
        em_carencia=agora > expira_em,
        dias_restantes=(expira_em - agora).days,
    )
