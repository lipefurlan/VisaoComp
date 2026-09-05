"""Login, licenca e escopo do token (§8, §16). Criterio de aceite da F0."""

from __future__ import annotations

from tests.api.conftest import assinar_licenca

CRED = {"email": "admin@demo.com.br", "senha": "segredo123"}


def _logar(cliente, **campos) -> dict:
    return cliente.post("/api/auth/login", json={**CRED, **campos})


def test_login_devolve_token_e_licenca(cliente, criar_usuario, chave_fornecedor, instalar_licenca):
    criar_usuario()
    instalar_licenca(assinar_licenca(chave_fornecedor))

    r = _logar(cliente)

    assert r.status_code == 200
    corpo = r.json()
    assert corpo["token_type"] == "bearer"
    assert corpo["usuario"]["email"] == CRED["email"]
    assert corpo["usuario"]["perfil"] == "admin"
    assert corpo["licenca"]["em_carencia"] is False
    assert corpo["access_token"]


def test_senha_errada_e_401(cliente, criar_usuario, chave_fornecedor, instalar_licenca):
    criar_usuario()
    instalar_licenca(assinar_licenca(chave_fornecedor))

    assert _logar(cliente, senha="errada").status_code == 401


def test_email_inexistente_e_401_igual_a_senha_errada(cliente, criar_usuario):
    """Mesma resposta nos dois casos: nao revela se o e-mail existe."""
    criar_usuario()

    inexistente = _logar(cliente, email="ninguem@demo.com.br")
    assert inexistente.status_code == 401
    assert inexistente.json()["detail"] == "E-mail ou senha incorretos"


def test_sem_licenca_instalada_bloqueia_login(cliente, criar_usuario):
    """Criterio da F0: sem licenca valida ninguem entra, mesmo com a senha certa."""
    criar_usuario()

    r = _logar(cliente)

    assert r.status_code == 403
    assert "licenca" in r.json()["detail"].lower()


def test_licenca_expirada_fora_da_carencia_bloqueia_login(
    cliente, criar_usuario, chave_fornecedor, instalar_licenca
):
    criar_usuario()
    instalar_licenca(assinar_licenca(chave_fornecedor, dias=-30))

    r = _logar(cliente)

    assert r.status_code == 403
    assert "expirada" in r.json()["detail"].lower()


def test_licenca_em_carencia_deixa_entrar_sinalizando(
    cliente, criar_usuario, chave_fornecedor, instalar_licenca
):
    """Expirada ha 2 dias: a fabrica nao para, mas a UI recebe o aviso."""
    criar_usuario()
    instalar_licenca(assinar_licenca(chave_fornecedor, dias=-2))

    r = _logar(cliente)

    assert r.status_code == 200
    assert r.json()["licenca"]["em_carencia"] is True


def test_usuario_inativo_nao_entra(cliente, criar_usuario, chave_fornecedor, instalar_licenca):
    criar_usuario(ativo=False)
    instalar_licenca(assinar_licenca(chave_fornecedor))

    assert _logar(cliente).status_code == 403


def test_eu_exige_token(cliente):
    assert cliente.get("/api/auth/eu").status_code == 401


def test_eu_recusa_token_invalido(cliente):
    r = cliente.get("/api/auth/eu", headers={"Authorization": "Bearer nao-e-um-jwt"})

    assert r.status_code == 401


def test_ambiente_exige_token(cliente):
    assert cliente.get("/api/sistema/ambiente").status_code == 401


def test_saude_e_publica(cliente):
    """`run_demo.ps1` espera a API subir sem credencial."""
    r = cliente.get("/api/sistema/saude")

    assert r.status_code == 200
    assert r.json() == {"status": "ok"}
