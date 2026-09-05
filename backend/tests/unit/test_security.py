from __future__ import annotations

import jwt
import pytest

from app.core.security import (
    conferir_senha,
    criar_token_acesso,
    gerar_hash_senha,
    ler_token_acesso,
)


def test_hash_de_senha_nao_guarda_texto_puro():
    hash_ = gerar_hash_senha("senha-secreta")

    assert "senha-secreta" not in hash_
    assert hash_.startswith("$argon2")
    assert conferir_senha("senha-secreta", hash_)
    assert not conferir_senha("senha-errada", hash_)


def test_hashes_da_mesma_senha_sao_diferentes():
    """Sal aleatorio: dois hashes iguais denunciariam ausencia de sal."""
    assert gerar_hash_senha("igual") != gerar_hash_senha("igual")


def test_hash_corrompido_nao_levanta():
    assert conferir_senha("qualquer", "nao-e-um-hash") is False


def test_token_carrega_empresa_e_perfil():
    token = criar_token_acesso(usuario_id=7, empresa_id=3, perfil="supervisor")
    dados = ler_token_acesso(token)

    assert dados["sub"] == "7"
    assert dados["empresa_id"] == 3
    assert dados["perfil"] == "supervisor"
    assert dados["escopo"] == "app"


def test_token_assinado_com_outra_chave_e_recusado():
    intruso = jwt.encode({"sub": "1", "empresa_id": 1}, "outra-chave", algorithm="HS256")

    with pytest.raises(jwt.PyJWTError):
        ler_token_acesso(intruso)
