"""Convite curto da tela do celular (ADR-008, §16).

Este e o unico caminho da plataforma que pode ficar exposto na internet sem
login, entao o que ele NAO abre importa tanto quanto o que ele abre.
"""

from __future__ import annotations

import pytest

from app.api.playground import ESCOPO_CONVITE
from app.core import tickets
from app.models import Perfil


@pytest.fixture
def projeto(cliente, autenticado):
    cabecalho = autenticado()
    criado = cliente.post("/api/projetos", json={"nome": "Tubos"}, headers=cabecalho).json()
    return criado, cabecalho


def _convite(cliente, projeto_id: int, cabecalho: dict[str, str], **params):
    return cliente.post(
        f"/api/projetos/{projeto_id}/playground/convite", params=params, headers=cabecalho
    )


def test_admin_emite_convite_com_caminho_pronto(cliente, projeto):
    criado, cabecalho = projeto

    resposta = _convite(cliente, criado["id"], cabecalho)

    assert resposta.status_code == 200
    corpo = resposta.json()
    assert corpo["projeto_id"] == criado["id"]
    assert corpo["expira_em_s"] == 30 * 60
    # O caminho ja vem montado porque quem le e um QR code, nao uma pessoa.
    assert corpo["caminho"] == f"/celular?p={criado['id']}&c={corpo['ticket']}"


def test_operador_nao_emite_convite(cliente, autenticado, projeto):
    criado, _ = projeto
    do_operador = autenticado(Perfil.operador)

    assert _convite(cliente, criado["id"], do_operador).status_code == 403


def test_convite_abre_o_contexto_sem_nenhum_login(cliente, projeto):
    criado, cabecalho = projeto
    ticket = _convite(cliente, criado["id"], cabecalho).json()["ticket"]

    # Sem cabecalho Authorization: e assim que o celular do professor chega.
    resposta = cliente.get(
        f"/api/projetos/{criado['id']}/playground/convite/contexto", params={"convite": ticket}
    )

    assert resposta.status_code == 200
    corpo = resposta.json()
    assert corpo["projeto_nome"] == "Tubos"
    # Sem modelo ativo ainda, mas a tela precisa saber disso sem quebrar.
    assert corpo["modelo"] is None


def test_contexto_nao_vaza_numero_nenhum_da_base(cliente, projeto):
    """O convite mostra o que desenhar na tela, nao o tamanho do acervo."""
    criado, cabecalho = projeto
    ticket = _convite(cliente, criado["id"], cabecalho).json()["ticket"]

    corpo = cliente.get(
        f"/api/projetos/{criado['id']}/playground/convite/contexto", params={"convite": ticket}
    ).json()

    # Conjunto EXATO, de proposito: se alguem acrescentar um campo ao contexto,
    # este teste quebra e obriga a decidir se aquele dado pode mesmo sair sem
    # login. Ja passaram por aqui `site_publico` (um endereco) e `conf_padrao`
    # (um ajuste) - nenhum dos dois diz nada sobre o acervo, que e o criterio.
    assert set(corpo) == {
        "projeto_id",
        "projeto_nome",
        "modelo",
        "modelo_versao",
        "classes",
        "conf_padrao",
        "site_publico",
    }


def test_sem_convite_e_sem_token_e_401(cliente, projeto):
    criado, _ = projeto

    resposta = cliente.get(f"/api/projetos/{criado['id']}/playground/convite/contexto")

    assert resposta.status_code == 401


def test_convite_falsificado_e_recusado(cliente, projeto):
    criado, _ = projeto

    resposta = cliente.get(
        f"/api/projetos/{criado['id']}/playground/convite/contexto",
        params={"convite": "9999999999.assinaturaInventada"},
    )

    assert resposta.status_code == 401


def test_convite_expirado_e_recusado(cliente, projeto):
    criado, _ = projeto
    # Emitido diretamente com validade negativa: nascer vencido e o mesmo que
    # vencer durante a banca, e nao exige congelar o relogio.
    vencido = tickets.emitir(f"{ESCOPO_CONVITE}:{criado['id']}", segundos=-1)

    resposta = cliente.get(
        f"/api/projetos/{criado['id']}/playground/convite/contexto", params={"convite": vencido}
    )

    assert resposta.status_code == 401


def test_convite_de_um_projeto_nao_abre_outro(cliente, projeto):
    """O id vai dentro da assinatura, entao trocar o da URL nao serve de nada."""
    criado, cabecalho = projeto
    outro = cliente.post("/api/projetos", json={"nome": "Outro"}, headers=cabecalho).json()
    ticket = _convite(cliente, criado["id"], cabecalho).json()["ticket"]

    resposta = cliente.get(
        f"/api/projetos/{outro['id']}/playground/convite/contexto", params={"convite": ticket}
    )

    assert resposta.status_code == 401


def test_convite_nao_abre_o_resto_da_plataforma(cliente, projeto):
    """A prova que sustenta expor isto na internet.

    Um convite valido nao serve como credencial em nenhuma outra rota - nem
    para ler o proprio projeto que ele libera.
    """
    criado, cabecalho = projeto
    ticket = _convite(cliente, criado["id"], cabecalho).json()["ticket"]

    for caminho in (
        "/api/projetos",
        f"/api/projetos/{criado['id']}",
        f"/api/projetos/{criado['id']}/resumo",
        f"/api/projetos/{criado['id']}/imagens",
        "/api/dashboard",
        "/api/sessoes",
        "/api/exportacoes/eventos.csv",
    ):
        resposta = cliente.get(caminho, params={"convite": ticket})
        assert resposta.status_code == 401, f"{caminho} aceitou o convite"


def test_validade_do_convite_tem_teto(cliente, projeto):
    """Um convite de validade longa vira uma senha permanente por descuido."""
    criado, cabecalho = projeto

    assert _convite(cliente, criado["id"], cabecalho, minutos=60 * 24).status_code == 422
    assert _convite(cliente, criado["id"], cabecalho, minutos=240).json()["expira_em_s"] == 4 * 3600
