"""§17: assinatura valida / forjada / expirada / carencia. Sem lista de revogacao no MVP."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from app.core import licenca as lic


def test_licenca_valida_e_aceita(par_ed25519, emitir_licenca):
    _, publica_b64 = par_ed25519
    resultado = lic.verificar(emitir_licenca(dias=365), publica_b64=publica_b64)

    assert resultado.empresa == "demo"
    assert resultado.plano == "completo"
    assert resultado.em_carencia is False
    assert 360 <= resultado.dias_restantes <= 365


def test_assinatura_de_outra_chave_e_recusada(par_ed25519, emitir_licenca):
    """Chave forjada: assinada por um par diferente do que o cliente conhece."""
    _, publica_b64 = par_ed25519
    intrusa = Ed25519PrivateKey.generate()

    with pytest.raises(lic.LicencaInvalida, match="assinatura"):
        lic.verificar(emitir_licenca(chave=intrusa), publica_b64=publica_b64)


def test_payload_adulterado_e_recusado(par_ed25519, emitir_licenca):
    _, publica_b64 = par_ed25519
    chave = emitir_licenca()
    cabecalho, corpo, assinatura = chave.split(".")
    adulterada = f"{cabecalho}.{corpo[:-4]}AAAA.{assinatura}"

    with pytest.raises(lic.LicencaInvalida):
        lic.verificar(adulterada, publica_b64=publica_b64)


def test_dentro_da_carencia_vale_mas_e_sinalizada(par_ed25519, emitir_licenca):
    """Expirada ha 3 dias: ainda abre, com `em_carencia=True` para a UI avisar."""
    _, publica_b64 = par_ed25519
    resultado = lic.verificar(
        emitir_licenca(dias=-3), publica_b64=publica_b64, agora=datetime.now(UTC)
    )

    assert resultado.em_carencia is True
    assert resultado.dias_restantes < 0


def test_fora_da_carencia_e_recusada(par_ed25519, emitir_licenca):
    """Carencia padrao e de 7 dias (§16); 10 dias depois do exp nao abre mais."""
    _, publica_b64 = par_ed25519

    with pytest.raises(lic.LicencaInvalida, match="expirada"):
        lic.verificar(emitir_licenca(dias=-10), publica_b64=publica_b64)


def test_limite_exato_da_carencia(par_ed25519, emitir_licenca):
    _, publica_b64 = par_ed25519
    chave = emitir_licenca(dias=0)
    expira = datetime.now(UTC)

    lic.verificar(chave, publica_b64=publica_b64, agora=expira + timedelta(days=7, seconds=-30))
    with pytest.raises(lic.LicencaInvalida):
        lic.verificar(chave, publica_b64=publica_b64, agora=expira + timedelta(days=7, seconds=30))


def test_sem_chave_publica_configurada(emitir_licenca):
    with pytest.raises(lic.LicencaInvalida, match="LICENSE_PUBLIC_KEY"):
        lic.verificar(emitir_licenca(), publica_b64="")


def test_chave_publica_malformada(emitir_licenca):
    with pytest.raises(lic.LicencaInvalida, match="malformada"):
        lic.verificar(emitir_licenca(), publica_b64="isso-nao-e-base64-de-32-bytes")


def test_claim_obrigatorio_ausente(par_ed25519):
    """`require` do PyJWT: sem `jti` a licenca nao passa."""
    _, publica_b64 = par_ed25519
    privada, _ = par_ed25519
    import jwt

    agora = datetime.now(UTC)
    sem_jti = jwt.encode(
        {"empresa": "demo", "iat": int(agora.timestamp()), "exp": int(agora.timestamp()) + 60},
        privada,
        algorithm="EdDSA",
    )

    with pytest.raises(lic.LicencaInvalida):
        lic.verificar(sem_jti, publica_b64=publica_b64)
