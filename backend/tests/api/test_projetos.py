"""Projetos, galeria, importacao e isolamento por empresa (§8, §16, §17)."""

from __future__ import annotations

from io import BytesIO

import pytest
from PIL import Image
from sqlalchemy.orm import Session

from app.models import Empresa, Perfil, Projeto


def _mini_export(pasta, *, n_imagens: int = 3) -> str:
    """Gera um export YOLO minimo, com carimbo de tempo separando dois blocos."""
    (pasta / "images").mkdir(parents=True)
    (pasta / "labels").mkdir(parents=True)
    (pasta / "classes.txt").write_text("Tubo Com Defeito\nTubo Normal\n", encoding="utf-8")

    # Duas fotos as 18:00 e o resto as 18:30: gap > 3 min = dois blocos.
    horarios = ["20250826_180000", "20250826_180010"] + [
        f"20250826_1830{n:02d}" for n in range(n_imagens - 2)
    ]
    for indice, carimbo in enumerate(horarios[:n_imagens]):
        buffer = BytesIO()
        Image.new("RGB", (80, 60), (indice * 40 % 255, 120, 200)).save(buffer, "JPEG")
        (pasta / "images" / f"{carimbo}_iOS.jpg").write_bytes(buffer.getvalue())
        (pasta / "labels" / f"{carimbo}_iOS.txt").write_text(
            "0 0.5 0.5 0.2 0.2\n1 0.25 0.25 0.1 0.1\n", encoding="utf-8"
        )
    return str(pasta)


@pytest.fixture
def projeto_com_imagens(cliente, autenticado, import_liberado):
    """Projeto com 4 imagens ja importadas, e o cabecalho de quem as importou."""
    cabecalho = autenticado()
    projeto = cliente.post("/api/projetos", json={"nome": "Tubos"}, headers=cabecalho).json()
    cliente.post(
        f"/api/projetos/{projeto['id']}/imagens/importar",
        json={"caminho": _mini_export(import_liberado / "export", n_imagens=4)},
        headers=cabecalho,
    )
    return projeto, cabecalho


class TestCriacao:
    def test_admin_cria_projeto(self, cliente, autenticado):
        r = cliente.post("/api/projetos", json={"nome": "Tubos"}, headers=autenticado())

        assert r.status_code == 201
        assert r.json()["slug"] == "tubos"

    def test_slug_perde_acento_e_espaco(self, cliente, autenticado):
        r = cliente.post(
            "/api/projetos", json={"nome": "Inspeção de Válvulas"}, headers=autenticado()
        )

        assert r.json()["slug"] == "inspecao-de-valvulas"

    def test_nome_repetido_e_409(self, cliente, autenticado):
        cabecalho = autenticado()
        cliente.post("/api/projetos", json={"nome": "Tubos"}, headers=cabecalho)

        r = cliente.post("/api/projetos", json={"nome": "Tubos"}, headers=cabecalho)

        assert r.status_code == 409

    def test_operador_nao_cria(self, cliente, autenticado):
        r = cliente.post(
            "/api/projetos", json={"nome": "Tubos"}, headers=autenticado(Perfil.operador)
        )

        assert r.status_code == 403

    def test_sem_token_e_401(self, cliente):
        assert cliente.post("/api/projetos", json={"nome": "X"}).status_code == 401


class TestIsolamentoEntreEmpresas:
    def test_projeto_de_outra_empresa_da_404(self, cliente, autenticado, sessao: Session):
        """§16: 404 e nao 403 - um 403 confirmaria que o id existe."""
        outra = Empresa(nome="Concorrente", slug="concorrente")
        sessao.add(outra)
        sessao.commit()
        alheio = Projeto(empresa_id=outra.id, nome="Segredo", slug="segredo")
        sessao.add(alheio)
        sessao.commit()

        r = cliente.get(f"/api/projetos/{alheio.id}", headers=autenticado())

        assert r.status_code == 404

    def test_listagem_nao_vaza_projeto_alheio(self, cliente, autenticado, sessao: Session):
        cabecalho = autenticado()
        cliente.post("/api/projetos", json={"nome": "Meu"}, headers=cabecalho)
        outra = Empresa(nome="Concorrente", slug="concorrente")
        sessao.add(outra)
        sessao.commit()
        sessao.add(Projeto(empresa_id=outra.id, nome="Segredo", slug="segredo"))
        sessao.commit()

        nomes = [p["nome"] for p in cliente.get("/api/projetos", headers=cabecalho).json()]

        assert nomes == ["Meu"]


class TestImportacao:
    def test_importa_export_yolo(self, cliente, autenticado, import_liberado):
        cabecalho = autenticado()
        projeto = cliente.post("/api/projetos", json={"nome": "Tubos"}, headers=cabecalho).json()
        caminho = _mini_export(import_liberado / "export", n_imagens=4)

        r = cliente.post(
            f"/api/projetos/{projeto['id']}/imagens/importar",
            json={"caminho": caminho},
            headers=cabecalho,
        )

        assert r.status_code == 200
        corpo = r.json()
        assert corpo["importadas"] == 4
        assert corpo["caixas"] == 8
        assert corpo["caixas_por_classe"] == {"Tubo Com Defeito": 4, "Tubo Normal": 4}
        assert corpo["classes_criadas"] == ["Tubo Com Defeito", "Tubo Normal"]
        # Gap de 30 min entre as duas primeiras fotos e as demais.
        assert len(corpo["sessoes_criadas"]) == 2

    def test_reimportar_a_mesma_pasta_so_duplica(self, cliente, autenticado, import_liberado):
        cabecalho = autenticado()
        projeto = cliente.post("/api/projetos", json={"nome": "Tubos"}, headers=cabecalho).json()
        caminho = _mini_export(import_liberado / "export")
        url = f"/api/projetos/{projeto['id']}/imagens/importar"
        cliente.post(url, json={"caminho": caminho}, headers=cabecalho)

        segunda = cliente.post(url, json={"caminho": caminho}, headers=cabecalho).json()

        assert segunda["importadas"] == 0
        assert segunda["duplicadas"] == 3

    def test_caminho_fora_de_import_roots_e_403(self, cliente, autenticado, import_liberado):
        cabecalho = autenticado()
        projeto = cliente.post("/api/projetos", json={"nome": "Tubos"}, headers=cabecalho).json()

        r = cliente.post(
            f"/api/projetos/{projeto['id']}/imagens/importar",
            json={"caminho": "C:/Windows/System32"},
            headers=cabecalho,
        )

        assert r.status_code == 403
        assert "IMPORT_ROOTS" in r.json()["detail"]

    def test_sessao_unica_ignora_o_gap(self, cliente, autenticado, import_liberado):
        cabecalho = autenticado()
        projeto = cliente.post("/api/projetos", json={"nome": "Tubos"}, headers=cabecalho).json()
        caminho = _mini_export(import_liberado / "export", n_imagens=4)

        r = cliente.post(
            f"/api/projetos/{projeto['id']}/imagens/importar",
            json={"caminho": caminho, "nome_sessao_unica": "rig-A"},
            headers=cabecalho,
        )

        assert r.json()["sessoes_criadas"] == ["rig-A"]

    def test_operador_nao_importa(self, cliente, autenticado, import_liberado, sessao: Session):
        cabecalho_admin = autenticado()
        projeto = cliente.post(
            "/api/projetos", json={"nome": "Tubos"}, headers=cabecalho_admin
        ).json()

        r = cliente.post(
            f"/api/projetos/{projeto['id']}/imagens/importar",
            json={"caminho": _mini_export(import_liberado / "export")},
            headers=autenticado(Perfil.operador),
        )

        assert r.status_code == 403


class TestGaleria:
    def test_lista_com_ticket(self, cliente, projeto_com_imagens):
        projeto, cabecalho = projeto_com_imagens

        corpo = cliente.get(f"/api/projetos/{projeto['id']}/imagens", headers=cabecalho).json()

        assert corpo["total"] == 4
        assert len(corpo["itens"]) == 4
        assert corpo["ticket"]
        assert all(i["total_caixas"] == 2 for i in corpo["itens"])

    def test_filtra_por_sessao(self, cliente, projeto_com_imagens):
        projeto, cabecalho = projeto_com_imagens
        sessoes = cliente.get(f"/api/projetos/{projeto['id']}/sessoes", headers=cabecalho).json()
        primeira = sessoes[0]

        corpo = cliente.get(
            f"/api/projetos/{projeto['id']}/imagens?sessao_id={primeira['id']}",
            headers=cabecalho,
        ).json()

        assert corpo["total"] == primeira["total_imagens"]

    def test_filtra_por_status(self, cliente, projeto_com_imagens):
        projeto, cabecalho = projeto_com_imagens

        revisadas = cliente.get(
            f"/api/projetos/{projeto['id']}/imagens?status=revisada", headers=cabecalho
        ).json()
        sem_rotulo = cliente.get(
            f"/api/projetos/{projeto['id']}/imagens?status=sem_rotulo", headers=cabecalho
        ).json()

        assert revisadas["total"] == 4
        assert sem_rotulo["total"] == 0

    def test_pagina(self, cliente, projeto_com_imagens):
        projeto, cabecalho = projeto_com_imagens

        pagina2 = cliente.get(
            f"/api/projetos/{projeto['id']}/imagens?pagina=2&por_pagina=3", headers=cabecalho
        ).json()

        assert pagina2["total"] == 4
        assert len(pagina2["itens"]) == 1


class TestArquivos:
    def test_sem_ticket_e_422(self, cliente):
        """O ticket e obrigatorio: sem ele o FastAPI recusa antes de tocar no disco."""
        assert cliente.get("/api/arquivos/demo/tubos/thumbs/a.jpg").status_code == 422

    def test_ticket_invalido_e_403(self, cliente):
        r = cliente.get("/api/arquivos/demo/tubos/thumbs/a.jpg?t=1799999999.forjado")

        assert r.status_code == 403

    def test_ticket_valido_serve_a_miniatura(self, cliente, projeto_com_imagens):
        """Caminho feliz: e ele que prova que a galeria realmente carrega."""
        projeto, cabecalho = projeto_com_imagens
        pagina = cliente.get(f"/api/projetos/{projeto['id']}/imagens", headers=cabecalho).json()
        imagem = pagina["itens"][0]

        r = cliente.get(f"/api/arquivos/{imagem['thumb']}?t={pagina['ticket']}")

        assert r.status_code == 200
        assert r.headers["content-type"] == "image/jpeg"
        assert r.headers["cache-control"] == "private, max-age=900"

    def test_ticket_de_outro_projeto_nao_serve(self, cliente, autenticado, projeto_com_imagens):
        """O escopo do ticket e o projeto: o do projeto B nao abre arquivo do A."""
        projeto, cabecalho = projeto_com_imagens
        pagina = cliente.get(f"/api/projetos/{projeto['id']}/imagens", headers=cabecalho).json()
        outro = cliente.post("/api/projetos", json={"nome": "Outro"}, headers=cabecalho).json()
        ticket_do_outro = cliente.get(
            f"/api/projetos/{outro['id']}/imagens", headers=cabecalho
        ).json()["ticket"]

        r = cliente.get(f"/api/arquivos/{pagina['itens'][0]['thumb']}?t={ticket_do_outro}")

        assert r.status_code == 403

    def test_ticket_valido_nao_le_fora_da_pasta_do_projeto(self, cliente, projeto_com_imagens):
        """Regressao: o prefixo valido do caminho autorizava o ticket, e o resto
        subia de novo com `..`.

        `demo/tubos/../../app.db` mantinha o prefixo que valida o ticket, resolvia
        para o SQLite inteiro (com os hashes de senha) e continuava "dentro do
        storage", que era a unica coisa conferida. O mesmo truque alcancava a
        pasta de outra empresa. Agora o alvo RESOLVIDO tem de cair dentro da
        pasta deste projeto.
        """
        from app.config import obter_config

        projeto, cabecalho = projeto_com_imagens
        ticket = cliente.get(f"/api/projetos/{projeto['id']}/imagens", headers=cabecalho).json()[
            "ticket"
        ]
        raiz = obter_config().STORAGE_ROOT
        (raiz / "app.db").write_bytes(b"SQLite format 3 -- hash-de-senha")
        alheia = raiz / "outra-empresa" / "proj" / "images"
        alheia.mkdir(parents=True, exist_ok=True)
        (alheia / "x.jpg").write_bytes(b"FOTO DE OUTRA EMPRESA")

        banco = cliente.get(f"/api/arquivos/demo/tubos/%2e%2e/%2e%2e/app.db?t={ticket}")
        outra = cliente.get(
            f"/api/arquivos/demo/tubos/%2e%2e/%2e%2e/outra-empresa/proj/images/x.jpg?t={ticket}"
        )

        assert banco.status_code == 403
        assert outra.status_code == 403

    def test_path_traversal_e_recusado(self, cliente, projeto_com_imagens):
        """`../` percent-encoded: sobrevive a normalizacao da URL e chega na rota.

        Escrito com `../` puro o teste nao testaria nada - o cliente HTTP resolve
        os segmentos antes de enviar, a requisicao cai no catch-all da SPA e
        volta 200 com o index.html.
        """
        projeto, cabecalho = projeto_com_imagens
        ticket = cliente.get(f"/api/projetos/{projeto['id']}/imagens", headers=cabecalho).json()[
            "ticket"
        ]

        r = cliente.get(f"/api/arquivos/tubos/%2e%2e/%2e%2e/%2e%2e/etc/passwd?t={ticket}")

        assert r.status_code == 403
