"""Upload de fotos pelo navegador (§6.2, §16).

E o caminho por onde a equipe de captura entrega o trabalho dela: se ele estiver
errado, a campanha inteira entra torta e ninguem percebe.
"""

from __future__ import annotations

import io
import zipfile

import pytest
from PIL import Image

from app.models import Perfil


def _jpeg(cor: tuple[int, int, int] = (10, 120, 200), tamanho=(80, 60)) -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", tamanho, cor).save(buffer, "JPEG")
    return buffer.getvalue()


@pytest.fixture
def projeto(cliente, autenticado, tmp_path, monkeypatch):
    from app.config import obter_config

    monkeypatch.setattr(obter_config(), "STORAGE_ROOT", tmp_path / "storage")
    cabecalho = autenticado()
    criado = cliente.post("/api/projetos", json={"nome": "Tubos"}, headers=cabecalho).json()
    return criado, cabecalho


def _enviar(cliente, projeto_id, cabecalho, arquivos, **dados):
    return cliente.post(
        f"/api/projetos/{projeto_id}/imagens",
        files=arquivos,
        data=dados,
        headers=cabecalho,
    )


def test_envia_fotos_criando_a_sessao(cliente, projeto):
    criado, cabecalho = projeto

    resposta = _enviar(
        cliente,
        criado["id"],
        cabecalho,
        [
            ("arquivos", ("rigA_01.jpg", _jpeg((10, 10, 10)), "image/jpeg")),
            ("arquivos", ("rigA_02.jpg", _jpeg((20, 20, 20)), "image/jpeg")),
        ],
        nova_sessao="rig-A",
    )

    assert resposta.status_code == 201
    corpo = resposta.json()
    assert corpo["importadas"] == 2
    assert corpo["sessoes_criadas"] == ["rig-A"]
    assert corpo["sem_rotulo"] == 2

    sessoes = cliente.get(f"/api/projetos/{criado['id']}/sessoes", headers=cabecalho).json()
    assert [s["nome"] for s in sessoes] == ["rig-A"]


def test_foto_repetida_e_ignorada_e_reportada(cliente, projeto):
    """Mandar a mesma pasta duas vezes e o caso comum, nao o erro."""
    criado, cabecalho = projeto
    igual = _jpeg((7, 7, 7))

    primeiro = _enviar(
        cliente,
        criado["id"],
        cabecalho,
        [("arquivos", ("a.jpg", igual, "image/jpeg"))],
        nova_sessao="rig-A",
    ).json()
    sessao_id = cliente.get(f"/api/projetos/{criado['id']}/sessoes", headers=cabecalho).json()[0][
        "id"
    ]
    # Mesmo conteudo, outro nome: o sha256 e do CONTEUDO.
    segundo = _enviar(
        cliente,
        criado["id"],
        cabecalho,
        [("arquivos", ("copia.jpg", igual, "image/jpeg"))],
        sessao_id=sessao_id,
    ).json()

    assert primeiro["importadas"] == 1
    assert segundo["importadas"] == 0 and segundo["duplicadas"] == 1


def test_zip_com_fotos_entra_como_lote(cliente, projeto):
    criado, cabecalho = projeto
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as zf:
        for n in range(3):
            zf.writestr(f"pasta/foto_{n}.jpg", _jpeg((n * 30, 60, 90)))
        zf.writestr("leiame.txt", b"nao e imagem")

    resposta = _enviar(
        cliente,
        criado["id"],
        cabecalho,
        [("arquivos", ("cartao.zip", buffer.getvalue(), "application/zip"))],
        nova_sessao="celular-C",
    )

    assert resposta.status_code == 201
    assert resposta.json()["importadas"] == 3


def test_nome_de_arquivo_nao_vira_caminho(cliente, projeto, tmp_path):
    """O disco e enderecado pelo sha256; o nome fica so como texto no banco."""
    criado, cabecalho = projeto

    resposta = _enviar(
        cliente,
        criado["id"],
        cabecalho,
        [("arquivos", ("..\\..\\app.db.jpg", _jpeg(), "image/jpeg"))],
        nova_sessao="rig-A",
    )

    assert resposta.status_code == 201
    assert resposta.json()["importadas"] == 1
    # Nada escrito fora da pasta do projeto.
    assert not (tmp_path / "app.db").exists()
    assert not (tmp_path / "storage" / "app.db").exists()


def test_zip_bomba_e_recusado(cliente, projeto):
    criado, cabecalho = projeto
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as zf:
        # 20 MB de zeros comprimem para alguns KB: razao muito acima do teto.
        zf.writestr("bomba.jpg", b"\0" * (20 * 1024 * 1024))

    resposta = _enviar(
        cliente,
        criado["id"],
        cabecalho,
        [("arquivos", ("bomba.zip", buffer.getvalue(), "application/zip"))],
        nova_sessao="x",
    )

    assert resposta.status_code == 400
    assert "desproporcional" in resposta.json()["detail"]


def test_arquivo_que_nao_e_imagem_e_reportado_sem_derrubar_o_lote(cliente, projeto):
    criado, cabecalho = projeto

    corpo = _enviar(
        cliente,
        criado["id"],
        cabecalho,
        [
            ("arquivos", ("boa.jpg", _jpeg(), "image/jpeg")),
            ("arquivos", ("quebrada.jpg", b"isto nao e um JPEG", "image/jpeg")),
        ],
        nova_sessao="rig-A",
    ).json()

    assert corpo["importadas"] == 1
    assert len(corpo["ilegiveis"]) == 1
    assert "quebrada.jpg" in corpo["ilegiveis"][0]


def test_sem_sessao_escolhida_e_400_com_instrucao(cliente, projeto):
    criado, cabecalho = projeto

    resposta = _enviar(
        cliente,
        criado["id"],
        cabecalho,
        [("arquivos", ("a.jpg", _jpeg(), "image/jpeg"))],
    )

    assert resposta.status_code == 400
    assert "sessao" in resposta.json()["detail"].lower()


def test_sessao_de_outro_projeto_e_404(cliente, projeto):
    criado, cabecalho = projeto
    outro = cliente.post("/api/projetos", json={"nome": "Outro"}, headers=cabecalho).json()
    _enviar(
        cliente,
        outro["id"],
        cabecalho,
        [("arquivos", ("a.jpg", _jpeg(), "image/jpeg"))],
        nova_sessao="do outro",
    )
    alheia = cliente.get(f"/api/projetos/{outro['id']}/sessoes", headers=cabecalho).json()[0]["id"]

    resposta = _enviar(
        cliente,
        criado["id"],
        cabecalho,
        [("arquivos", ("b.jpg", _jpeg((9, 9, 9)), "image/jpeg"))],
        sessao_id=alheia,
    )

    assert resposta.status_code == 404


def test_operador_nao_envia_fotos(cliente, autenticado, projeto):
    criado, _ = projeto
    do_operador = autenticado(Perfil.operador)

    resposta = _enviar(
        cliente,
        criado["id"],
        do_operador,
        [("arquivos", ("a.jpg", _jpeg(), "image/jpeg"))],
        nova_sessao="x",
    )

    assert resposta.status_code == 403
