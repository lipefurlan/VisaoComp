"""Convite de acesso: criar a propria conta na empresa (ADR-011, §16).

Esta e a unica rota da plataforma que cria usuario a partir da internet, sem
ninguem autenticado do outro lado. O que ela NAO deixa fazer importa mais que o
que ela deixa.
"""

from __future__ import annotations

import pytest

from app.api.convites_acesso import _escopo
from app.core import tickets
from app.models import Perfil


@pytest.fixture
def admin(cliente, autenticado):
    return autenticado()


def _convite(cliente, cabecalho, **params):
    return cliente.post("/api/convites-acesso", params=params, headers=cabecalho)


def _registrar(cliente, corpo):
    return cliente.post("/api/auth/registrar", json=corpo)


def _corpo(ticket: str, empresa_id: int = 1, **extra) -> dict:
    return {
        "convite": ticket,
        "empresa_id": empresa_id,
        "nome": "Professora Ana",
        "email": "ana@banca.exemplo",
        "senha": "senhaboa12345",
        **extra,
    }


def test_convite_traz_o_caminho_pronto(cliente, admin):
    resposta = _convite(cliente, admin, minutos=120)

    assert resposta.status_code == 200
    corpo = resposta.json()
    assert corpo["perfil"] == "operador"
    assert corpo["expira_em_s"] == 120 * 60
    assert corpo["caminho"] == (f"/entrar?e={corpo['empresa_id']}&c={corpo['ticket']}&d=/inspecao")


def test_cria_a_conta_e_ja_devolve_o_login(cliente, admin):
    """Devolver o login evita pedir a mesma senha duas vezes seguidas."""
    ticket = _convite(cliente, admin).json()["ticket"]

    resposta = _registrar(cliente, _corpo(ticket))

    assert resposta.status_code == 201
    corpo = resposta.json()
    assert corpo["usuario"]["perfil"] == "operador"
    assert corpo["usuario"]["email"] == "ana@banca.exemplo"
    assert corpo["access_token"]
    # E o login normal funciona depois, com a senha que ela escolheu.
    entrou = cliente.post(
        "/api/auth/login", json={"email": "ana@banca.exemplo", "senha": "senhaboa12345"}
    )
    assert entrou.status_code == 200


def test_quem_se_cadastra_nao_escolhe_o_perfil(cliente, admin):
    """A trava central: nao existe caminho que crie um admin por convite."""
    ticket = _convite(cliente, admin).json()["ticket"]

    corpo = _corpo(ticket)
    corpo["perfil"] = "admin"  # tentativa explicita
    resposta = _registrar(cliente, corpo)

    assert resposta.status_code == 201
    assert resposta.json()["usuario"]["perfil"] == "operador"


def test_convite_expirado_nao_cria_conta(cliente, admin, sessao):
    from sqlalchemy import func, select

    from app.models.usuario import Usuario

    antes = sessao.scalar(select(func.count(Usuario.id)))
    vencido = tickets.emitir(_escopo(1), segundos=-1)

    resposta = _registrar(cliente, _corpo(vencido))

    assert resposta.status_code == 401
    assert sessao.scalar(select(func.count(Usuario.id))) == antes


def test_convite_forjado_e_recusado(cliente, admin):
    resposta = _registrar(cliente, _corpo("9999999999.assinaturaInventada"))

    assert resposta.status_code == 401


def test_trocar_a_empresa_na_url_invalida_a_assinatura(cliente, admin, sessao):
    """O `empresa_id` viaja na URL, mas entra no escopo assinado."""
    from app.models.empresa import Empresa

    outra = Empresa(nome="Rival", slug="rival")
    sessao.add(outra)
    sessao.commit()
    ticket = _convite(cliente, admin).json()["ticket"]

    resposta = _registrar(cliente, _corpo(ticket, empresa_id=outra.id))

    assert resposta.status_code == 401


def test_email_repetido_e_409_com_saida(cliente, admin):
    ticket = _convite(cliente, admin).json()["ticket"]
    _registrar(cliente, _corpo(ticket))

    repetido = _registrar(cliente, _corpo(ticket))

    assert repetido.status_code == 409
    assert "login" in repetido.json()["detail"].lower()


def test_senha_curta_e_recusada(cliente, admin):
    ticket = _convite(cliente, admin).json()["ticket"]

    resposta = _registrar(cliente, _corpo(ticket, senha="1234"))

    assert resposta.status_code == 422


def test_operador_nao_emite_convite(cliente, autenticado, admin):
    do_operador = autenticado(Perfil.operador)

    assert _convite(cliente, do_operador).status_code == 403


def test_destino_nao_pode_virar_redirecionamento_aberto(cliente, admin):
    """`//outro.site` e URL absoluta disfarcada de caminho."""
    assert _convite(cliente, admin, destino="//evil.example").status_code == 400
    assert _convite(cliente, admin, destino="https://evil.example").status_code == 400
    assert _convite(cliente, admin, destino="/dashboard").status_code == 200


def test_validade_tem_teto(cliente, admin):
    assert _convite(cliente, admin, minutos=60 * 24).status_code == 422
    assert _convite(cliente, admin, minutos=480).json()["expira_em_s"] == 8 * 3600


def test_convite_nao_serve_como_credencial_em_outra_rota(cliente, admin):
    """Ele cria conta. Nao abre nada por si so."""
    ticket = _convite(cliente, admin).json()["ticket"]

    for caminho in ("/api/projetos", "/api/dashboard", "/api/usuarios", "/api/linhas"):
        resposta = cliente.get(caminho, params={"convite": ticket, "c": ticket})
        assert resposta.status_code == 401, f"{caminho} aceitou o convite"
