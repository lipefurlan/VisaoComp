from __future__ import annotations

import base64
from datetime import UTC, datetime, timedelta

import jwt
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey


@pytest.fixture
def par_ed25519() -> tuple[Ed25519PrivateKey, str]:
    """Par de chaves descartavel: privada (objeto) e publica em base64 raw."""
    privada = Ed25519PrivateKey.generate()
    publica_b64 = base64.b64encode(
        privada.public_key().public_bytes(
            encoding=serialization.Encoding.Raw,
            format=serialization.PublicFormat.Raw,
        )
    ).decode()
    return privada, publica_b64


@pytest.fixture
def emitir_licenca(par_ed25519):
    """Fabrica de licencas assinadas, com validade parametrizavel."""
    privada, _ = par_ed25519

    def _emitir(*, empresa: str = "demo", dias: int = 365, chave=None, **extra) -> str:
        agora = datetime.now(UTC)
        payload = {
            "empresa": empresa,
            "plano": "completo",
            "jti": extra.pop("jti", "teste-0001"),
            "iat": int(agora.timestamp()),
            "exp": int((agora + timedelta(days=dias)).timestamp()),
            **extra,
        }
        return jwt.encode(payload, chave or privada, algorithm="EdDSA")

    return _emitir
