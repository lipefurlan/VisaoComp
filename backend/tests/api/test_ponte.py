"""Ponte do QR fixo (`/api/ponte`).

E uma rota sem login que EMITE convite, entao o que importa e quando ela se
recusa: fora da janela aberta por admin/supervisor, ela nao entrega nada.
"""

from __future__ import annotations

import time
from datetime import timedelta
from urllib.parse import parse_qs, urlsplit

import pytest

from app.api.playground import ESCOPO_CONVITE
from app.core import tickets
from app.models import Perfil
from app.models.base import agora_utc
from app.models.projeto import Projeto


@pytest.fixture
def projeto(cliente, autenticado):
    cabecalho = autenticado()
    criado = cliente.post("/api/projetos", json={"nome": "Lego"}, headers=cabecalho).json()
    return criado, cabecalho


def _abrir(cliente, projeto_id, cabecalho, **params):
    return cliente.post(
        f"/api/projetos/{projeto_id}/playground/ponte", params=params, headers=cabecalho
    )


def _seguir(cliente):
    return cliente.get("/api/ponte", follow_redirects=False)


def test_fechada_nao_emite_convite(cliente, projeto):
    resposta = _seguir(cliente)

    assert resposta.status_code == 200
    assert "location" not in resposta.headers
    assert "Demonstração encerrada" in resposta.text
    assert resposta.headers["cache-control"] == "no-store"


def test_aberta_leva_ao_celular_com_convite_valido(cliente, projeto):
    criado, cabecalho = projeto
    assert _abrir(cliente, criado["id"], cabecalho, minutos=60).json()["aberta"] is True

    resposta = _seguir(cliente)

    assert resposta.status_code == 302
    assert resposta.headers["cache-control"] == "no-store"
    destino = urlsplit(resposta.headers["location"])
    assert destino.path == "/celular"
    busca = parse_qs(destino.query)
    assert busca["p"] == [str(criado["id"])]
    ticket = busca["c"][0]
    assert tickets.verificar(ticket, f"{ESCOPO_CONVITE}:{criado['id']}")
    # E o convite abre a tela do celular de verdade, sem login.
    contexto = cliente.get(
        f"/api/projetos/{criado['id']}/playground/convite/contexto", params={"convite": ticket}
    )
    assert contexto.status_code == 200


def test_convite_nao_dura_mais_que_a_janela(cliente, projeto):
    criado, cabecalho = projeto
    _abrir(cliente, criado["id"], cabecalho, minutos=10)

    ticket = parse_qs(urlsplit(_seguir(cliente).headers["location"]).query)["c"][0]

    expira = int(ticket.split(".", 1)[0])
    assert expira <= time.time() + 10 * 60 + 1


def test_operador_nao_abre_nem_encerra(cliente, autenticado, projeto):
    criado, _ = projeto
    do_operador = autenticado(Perfil.operador)

    assert _abrir(cliente, criado["id"], do_operador).status_code == 403
    assert (
        cliente.delete(
            f"/api/projetos/{criado['id']}/playground/ponte", headers=do_operador
        ).status_code
        == 403
    )
    # Ler o estado pode: o operador ve se a demonstracao esta no ar.
    estado = cliente.get(f"/api/projetos/{criado['id']}/playground/ponte", headers=do_operador)
    assert estado.status_code == 200
    assert estado.json()["aberta"] is False


def test_encerrar_fecha_na_hora(cliente, projeto):
    criado, cabecalho = projeto
    _abrir(cliente, criado["id"], cabecalho)

    saida = cliente.delete(f"/api/projetos/{criado['id']}/playground/ponte", headers=cabecalho)

    assert saida.json()["aberta"] is False
    assert _seguir(cliente).status_code == 200


def test_janela_vencida_conta_como_fechada(cliente, sessao, projeto):
    criado, cabecalho = projeto
    _abrir(cliente, criado["id"], cabecalho)
    registro = sessao.get(Projeto, criado["id"])
    registro.ponte_aberta_ate = agora_utc() - timedelta(seconds=1)
    sessao.commit()

    assert _seguir(cliente).status_code == 200
    estado = cliente.get(f"/api/projetos/{criado['id']}/playground/ponte", headers=cabecalho)
    assert estado.json() | {"link_fixo": None} == {
        "projeto_id": criado["id"],
        "aberta": False,
        "aberta_ate": None,
        "restam_s": 0,
        "link_fixo": None,
    }


def test_abrir_outro_projeto_fecha_o_anterior(cliente, projeto):
    """Um QR leva a um lugar so."""
    lego, cabecalho = projeto
    tubos = cliente.post("/api/projetos", json={"nome": "Tubos"}, headers=cabecalho).json()
    _abrir(cliente, lego["id"], cabecalho)

    _abrir(cliente, tubos["id"], cabecalho)

    destino = parse_qs(urlsplit(_seguir(cliente).headers["location"]).query)
    assert destino["p"] == [str(tubos["id"])]
    lego_estado = cliente.get(f"/api/projetos/{lego['id']}/playground/ponte", headers=cabecalho)
    assert lego_estado.json()["aberta"] is False


def test_link_fixo_vem_do_site_publico(cliente, projeto, monkeypatch):
    from app.config import obter_config

    monkeypatch.setattr(obter_config(), "SITE_PUBLICO", "https://detecta.exemplo.com.br/")
    criado, cabecalho = projeto

    estado = cliente.get(f"/api/projetos/{criado['id']}/playground/ponte", headers=cabecalho)

    assert estado.json()["link_fixo"] == "https://detecta.exemplo.com.br/banca"


def test_janela_tem_teto(cliente, projeto):
    criado, cabecalho = projeto

    assert _abrir(cliente, criado["id"], cabecalho, minutos=5 * 60).status_code == 422
