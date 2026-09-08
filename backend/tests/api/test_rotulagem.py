"""Classes, caixas e export YOLO (§6.1, §6.3)."""

from __future__ import annotations

import io
import zipfile

import pytest

from app.models import Perfil
from tests.api.test_projetos import _mini_export


@pytest.fixture
def projeto_rotulado(cliente, autenticado, import_liberado):
    """Projeto com 4 imagens e 2 classes, ja importadas."""
    cabecalho = autenticado()
    projeto = cliente.post("/api/projetos", json={"nome": "Tubos"}, headers=cabecalho).json()
    cliente.post(
        f"/api/projetos/{projeto['id']}/imagens/importar",
        json={"caminho": _mini_export(import_liberado / "export", n_imagens=4)},
        headers=cabecalho,
    )
    detalhe = cliente.get(f"/api/projetos/{projeto['id']}", headers=cabecalho).json()
    pagina = cliente.get(f"/api/projetos/{projeto['id']}/imagens", headers=cabecalho).json()
    return detalhe, pagina["itens"], cabecalho


class TestClasses:
    def test_cria_com_class_id_sequencial(self, cliente, projeto_rotulado):
        projeto, _, cabecalho = projeto_rotulado

        r = cliente.post(
            f"/api/projetos/{projeto['id']}/classes",
            json={"nome": "Tubo Rachado", "eh_defeito": True},
            headers=cabecalho,
        )

        assert r.status_code == 201
        # Ja existiam class_id 0 e 1 vindos do import.
        assert r.json()["class_id"] == 2
        assert r.json()["eh_defeito"] is True

    def test_projeto_vazio_numera_do_zero_e_a_segunda_classe_entra(self, cliente, autenticado):
        """Projeto criado na tela, sem import: 0, depois 1.

        A segunda classe e o caso que quebrava. Todo teste de numeracao ate
        aqui partia de um projeto ja importado, com class_id 0 e 1 na base;
        num projeto novo o maior class_id existente e ZERO, e `max(...) or -1`
        devolvia -1 porque zero e falso. A segunda classe renascia como 0 e
        batia no UNIQUE(projeto_id, class_id) - 500 na cara de quem cadastrava.
        """
        cabecalho = autenticado()
        projeto = cliente.post("/api/projetos", json={"nome": "Pessoas"}, headers=cabecalho).json()

        criadas = [
            cliente.post(
                f"/api/projetos/{projeto['id']}/classes",
                json={"nome": nome, "eh_defeito": False},
                headers=cabecalho,
            )
            for nome in ("Palorca", "Furlan")
        ]

        assert [r.status_code for r in criadas] == [201, 201]
        assert [r.json()["class_id"] for r in criadas] == [0, 1]
        # E as duas continuam la: nao houve troca silenciosa de uma pela outra.
        detalhe = cliente.get(f"/api/projetos/{projeto['id']}", headers=cabecalho).json()
        assert [c["nome"] for c in detalhe["classes"]] == ["Palorca", "Furlan"]

    def test_nome_repetido_e_409(self, cliente, projeto_rotulado):
        projeto, _, cabecalho = projeto_rotulado

        r = cliente.post(
            f"/api/projetos/{projeto['id']}/classes",
            json={"nome": "tubo normal"},
            headers=cabecalho,
        )

        assert r.status_code == 409

    def test_renomear_preserva_o_class_id(self, cliente, projeto_rotulado):
        """§6.1: renomear nao pode invalidar os .txt ja escritos."""
        projeto, _, cabecalho = projeto_rotulado
        alvo = projeto["classes"][0]

        r = cliente.patch(
            f"/api/projetos/{projeto['id']}/classes/{alvo['id']}",
            json={"nome": "Tubo Amassado", "eh_defeito": True},
            headers=cabecalho,
        )

        assert r.json()["class_id"] == alvo["class_id"]
        assert r.json()["nome"] == "Tubo Amassado"

    def test_remover_classe_com_caixas_exige_confirmacao(self, cliente, projeto_rotulado):
        projeto, _, cabecalho = projeto_rotulado
        alvo = projeto["classes"][0]

        r = cliente.delete(f"/api/projetos/{projeto['id']}/classes/{alvo['id']}", headers=cabecalho)

        assert r.status_code == 409
        assert "caixas" in r.json()["detail"]

    def test_remover_compacta_os_indices(self, cliente, projeto_rotulado):
        """Sem compactar, `nc` no data.yaml deixaria de bater com os indices dos .txt."""
        projeto, _, cabecalho = projeto_rotulado
        primeira = projeto["classes"][0]

        r = cliente.delete(
            f"/api/projetos/{projeto['id']}/classes/{primeira['id']}?confirmar=true",
            headers=cabecalho,
        )

        assert r.status_code == 200
        assert r.json()["classes_remapeadas"] == 1
        restantes = cliente.get(f"/api/projetos/{projeto['id']}", headers=cabecalho).json()
        assert [c["class_id"] for c in restantes["classes"]] == [0]

    def test_operador_nao_mexe_em_classes(self, cliente, projeto_rotulado, autenticado):
        projeto, _, _ = projeto_rotulado

        r = cliente.post(
            f"/api/projetos/{projeto['id']}/classes",
            json={"nome": "Nova"},
            headers=autenticado(Perfil.operador),
        )

        assert r.status_code == 403


class TestCaixas:
    def test_le_caixas_em_pixels(self, cliente, projeto_rotulado):
        _, imagens, cabecalho = projeto_rotulado

        r = cliente.get(f"/api/imagens/{imagens[0]['id']}/anotacoes", headers=cabecalho)

        corpo = r.json()
        assert len(corpo["caixas"]) == 2
        # A caixa 0.5/0.5/0.2/0.2 numa imagem de 80x60 vira 40+-8 por 30+-6.
        primeira = next(c for c in corpo["caixas"] if abs(c["x1"] - 32) < 1)
        assert primeira["x2"] == pytest.approx(48, abs=1)
        assert primeira["y1"] == pytest.approx(24, abs=1)

    def test_salvar_substitui_tudo(self, cliente, projeto_rotulado):
        """Substituicao total, nao merge: caixa apagada nao pode ressuscitar."""
        projeto, imagens, cabecalho = projeto_rotulado
        classe = projeto["classes"][0]["id"]

        r = cliente.put(
            f"/api/imagens/{imagens[0]['id']}/anotacoes",
            json={"caixas": [{"classe_id": classe, "x1": 10, "y1": 10, "x2": 30, "y2": 30}]},
            headers=cabecalho,
        )

        assert r.status_code == 200
        assert len(r.json()["caixas"]) == 1
        assert r.json()["status"] == "revisada"

    def test_round_trip_pixel_preserva_a_caixa(self, cliente, projeto_rotulado):
        projeto, imagens, cabecalho = projeto_rotulado
        classe = projeto["classes"][0]["id"]

        cliente.put(
            f"/api/imagens/{imagens[0]['id']}/anotacoes",
            json={"caixas": [{"classe_id": classe, "x1": 10, "y1": 12, "x2": 30, "y2": 36}]},
            headers=cabecalho,
        )
        lida = cliente.get(f"/api/imagens/{imagens[0]['id']}/anotacoes", headers=cabecalho).json()[
            "caixas"
        ][0]

        assert (lida["x1"], lida["y1"]) == pytest.approx((10, 12), abs=0.1)
        assert (lida["x2"], lida["y2"]) == pytest.approx((30, 36), abs=0.1)

    def test_sem_objetos_e_negativo_explicito(self, cliente, projeto_rotulado):
        _, imagens, cabecalho = projeto_rotulado

        r = cliente.put(
            f"/api/imagens/{imagens[0]['id']}/anotacoes",
            json={"caixas": [], "sem_objetos": True},
            headers=cabecalho,
        )

        assert r.json()["sem_objetos"] is True
        assert r.json()["status"] == "revisada"
        assert r.json()["caixas"] == []

    def test_sem_objetos_com_caixa_e_contradicao(self, cliente, projeto_rotulado):
        projeto, imagens, cabecalho = projeto_rotulado
        classe = projeto["classes"][0]["id"]

        r = cliente.put(
            f"/api/imagens/{imagens[0]['id']}/anotacoes",
            json={
                "caixas": [{"classe_id": classe, "x1": 1, "y1": 1, "x2": 9, "y2": 9}],
                "sem_objetos": True,
            },
            headers=cabecalho,
        )

        assert r.status_code == 422

    def test_classe_de_outro_projeto_e_recusada(self, cliente, projeto_rotulado):
        _, imagens, cabecalho = projeto_rotulado
        outro = cliente.post("/api/projetos", json={"nome": "Outro"}, headers=cabecalho).json()
        alheia = cliente.post(
            f"/api/projetos/{outro['id']}/classes", json={"nome": "Alheia"}, headers=cabecalho
        ).json()

        r = cliente.put(
            f"/api/imagens/{imagens[0]['id']}/anotacoes",
            json={"caixas": [{"classe_id": alheia["id"], "x1": 1, "y1": 1, "x2": 9, "y2": 9}]},
            headers=cabecalho,
        )

        assert r.status_code == 422

    def test_imagem_de_outra_empresa_da_404(self, cliente, projeto_rotulado):
        _, _, cabecalho = projeto_rotulado

        assert cliente.get("/api/imagens/999999/anotacoes", headers=cabecalho).status_code == 404


class TestExport:
    def test_zip_tem_o_formato_do_label_studio(self, cliente, projeto_rotulado):
        projeto, _, cabecalho = projeto_rotulado

        r = cliente.get(f"/api/projetos/{projeto['id']}/export.zip", headers=cabecalho)

        assert r.status_code == 200
        with zipfile.ZipFile(io.BytesIO(r.content)) as pacote:
            nomes = pacote.namelist()
            assert "classes.txt" in nomes
            assert "notes.json" in nomes
            assert sum(1 for n in nomes if n.startswith("images/")) == 4
            assert sum(1 for n in nomes if n.startswith("labels/")) == 4
            # A ordem do classes.txt E o class_id (§6.1).
            classes = pacote.read("classes.txt").decode().splitlines()
            assert classes == ["Tubo Com Defeito", "Tubo Normal"]

    def test_labels_do_zip_sao_validos(self, cliente, projeto_rotulado):
        from app.services.yolo import ler_caixas

        projeto, _, cabecalho = projeto_rotulado
        r = cliente.get(f"/api/projetos/{projeto['id']}/export.zip", headers=cabecalho)

        with zipfile.ZipFile(io.BytesIO(r.content)) as pacote:
            for nome in (n for n in pacote.namelist() if n.startswith("labels/")):
                caixas = ler_caixas(pacote.read(nome).decode(), nc=2)
                assert len(caixas) == 2
