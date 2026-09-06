"""Cadastros da tela de Configuracoes: linhas, cameras, usuarios e licenca (§6.10, §16)."""

from __future__ import annotations

import pytest
from sqlalchemy.orm import Session

from app.models import Empresa, Perfil


@pytest.fixture
def admin(cliente, autenticado):
    return autenticado()


@pytest.fixture
def projeto(cliente, admin):
    return cliente.post("/api/projetos", json={"nome": "Tubos"}, headers=admin).json()


# ---- linhas ------------------------------------------------------------


def test_criar_e_listar_linha(cliente, admin):
    criada = cliente.post(
        "/api/linhas", json={"nome": "Extrusora 1", "meta_latencia_ms": 400}, headers=admin
    )

    assert criada.status_code == 201
    assert criada.json()["meta_latencia_ms"] == 400
    assert [linha["nome"] for linha in cliente.get("/api/linhas", headers=admin).json()] == [
        "Extrusora 1"
    ]


def test_patch_de_linha_muda_so_o_que_veio(cliente, admin):
    """`exclude_unset`: um PATCH parcial nao pode zerar o resto."""
    linha = cliente.post(
        "/api/linhas",
        json={"nome": "Extrusora 1", "meta_latencia_ms": 400, "custo_unitario_nc": 12.5},
        headers=admin,
    ).json()

    depois = cliente.patch(
        f"/api/linhas/{linha['id']}", json={"nome": "Extrusora A"}, headers=admin
    ).json()

    assert depois["nome"] == "Extrusora A"
    assert depois["meta_latencia_ms"] == 400
    assert depois["custo_unitario_nc"] == 12.5


def test_linha_e_desativada_nao_apagada(cliente, admin):
    """Sessoes de inspecao antigas apontam para a linha: apagar reescreveria o historico."""
    linha = cliente.post("/api/linhas", json={"nome": "Extrusora 1"}, headers=admin).json()

    assert cliente.delete(f"/api/linhas/{linha['id']}", headers=admin).json()["ativo"] is False
    assert cliente.get("/api/linhas", headers=admin).json() == []
    assert len(cliente.get("/api/linhas?incluir_inativas=true", headers=admin).json()) == 1


def test_operador_nao_cria_linha(cliente, autenticado, admin):
    do_operador = autenticado(Perfil.operador)

    assert cliente.post("/api/linhas", json={"nome": "X"}, headers=do_operador).status_code == 403


def test_linha_de_outra_empresa_e_404(cliente, admin, sessao: Session):
    from app.models.linha import Linha

    outra = Empresa(nome="Rival", slug="rival")
    sessao.add(outra)
    sessao.commit()
    alheia = Linha(empresa_id=outra.id, nome="Linha da Rival")
    sessao.add(alheia)
    sessao.commit()

    # 404 e nao 403: um 403 confirmaria que o id existe (§16).
    assert cliente.get("/api/linhas", headers=admin).json() == []
    alterar = cliente.patch(f"/api/linhas/{alheia.id}", json={"nome": "x"}, headers=admin)
    assert alterar.status_code == 404


# ---- cameras -----------------------------------------------------------


def _camera(cliente, projeto_id: int, cabecalho, **extra):
    corpo = {"nome": "Rig", "tipo": "usb", "fonte": "1", **extra}
    return cliente.post(f"/api/projetos/{projeto_id}/cameras", json=corpo, headers=cabecalho)


def test_editar_fonte_da_camera_invalida_o_teste_anterior(cliente, admin, projeto, sessao: Session):
    """O indice USB muda entre boots. O teste antigo valia para a fonte ANTIGA."""
    from datetime import UTC, datetime

    from app.models.inspecao import Camera

    camera = _camera(cliente, projeto["id"], admin).json()
    registro = sessao.get(Camera, camera["id"])
    registro.testada_em = datetime.now(UTC)
    registro.ultimo_teste_ok = True
    sessao.commit()

    depois = cliente.patch(
        f"/api/cameras/{camera['id']}", json={"fonte": "2"}, headers=admin
    ).json()

    assert depois["fonte"] == "2"
    assert depois["testada_em"] is None
    assert depois["ultimo_teste_ok"] is None


def test_editar_so_o_nome_preserva_o_teste(cliente, admin, projeto, sessao: Session):
    from datetime import UTC, datetime

    from app.models.inspecao import Camera

    camera = _camera(cliente, projeto["id"], admin).json()
    registro = sessao.get(Camera, camera["id"])
    registro.testada_em = datetime.now(UTC)
    registro.ultimo_teste_ok = True
    sessao.commit()

    depois = cliente.patch(
        f"/api/cameras/{camera['id']}", json={"nome": "Rig da bancada"}, headers=admin
    ).json()

    assert depois["nome"] == "Rig da bancada"
    assert depois["testada_em"] is not None


def test_camera_com_inspecao_ativa_nao_e_desativada(cliente, admin, projeto, sessao: Session):
    from datetime import UTC, datetime

    from app.models.inspecao import SessaoInspecao, StatusInspecao

    camera = _camera(cliente, projeto["id"], admin).json()
    sessao.add(
        SessaoInspecao(
            empresa_id=1,
            projeto_id=projeto["id"],
            camera_id=camera["id"],
            status=StatusInspecao.ativa,
            iniciada_em=datetime.now(UTC),
        )
    )
    sessao.commit()

    resposta = cliente.delete(f"/api/cameras/{camera['id']}", headers=admin)

    assert resposta.status_code == 409


# ---- usuarios ----------------------------------------------------------


def test_criar_usuario_e_entrar_com_ele(cliente, admin):
    criado = cliente.post(
        "/api/usuarios",
        json={
            "nome": "Guilherme",
            "email": "GUILHERME@Demo.com.br",
            "senha": "segredo12345",
            "perfil": "operador",
        },
        headers=admin,
    )

    assert criado.status_code == 201
    # E-mail normalizado: senao "Fulano@x" e "fulano@x" viram dois cadastros.
    assert criado.json()["email"] == "guilherme@demo.com.br"
    assert "senha" not in criado.json() and "senha_hash" not in criado.json()

    entrou = cliente.post(
        "/api/auth/login", json={"email": "guilherme@demo.com.br", "senha": "segredo12345"}
    )
    assert entrou.status_code == 200


def test_email_repetido_e_409_com_mensagem_util(cliente, admin):
    corpo = {"nome": "A", "email": "a@demo.com.br", "senha": "segredo12345", "perfil": "operador"}
    cliente.post("/api/usuarios", json=corpo, headers=admin)

    repetido = cliente.post("/api/usuarios", json=corpo, headers=admin)

    assert repetido.status_code == 409
    assert "e-mail" in repetido.json()["detail"].lower()


def test_nao_da_para_ficar_sem_administrador(cliente, admin, autenticado, sessao: Session):
    """Sem admin ativo, a empresa fica trancada para fora das proprias configuracoes."""
    from app.models.usuario import Usuario

    eu = sessao.scalars(
        __import__("sqlalchemy").select(Usuario).where(Usuario.perfil == Perfil.admin)
    ).first()

    resposta = cliente.patch(f"/api/usuarios/{eu.id}", json={"ativo": False}, headers=admin)

    assert resposta.status_code == 409
    assert "ultimo administrador" in resposta.json()["detail"].lower()


def test_com_outro_admin_a_troca_e_permitida(cliente, admin, sessao: Session):
    import sqlalchemy

    from app.models.usuario import Usuario

    cliente.post(
        "/api/usuarios",
        json={"nome": "B", "email": "b@demo.com.br", "senha": "segredo12345", "perfil": "admin"},
        headers=admin,
    )
    eu = sessao.scalars(
        sqlalchemy.select(Usuario).where(Usuario.email == "admin@demo.com.br")
    ).first()

    desativar = cliente.patch(f"/api/usuarios/{eu.id}", json={"ativo": False}, headers=admin)
    assert desativar.status_code == 200


def test_trocar_senha_pelo_patch(cliente, admin):
    novo = cliente.post(
        "/api/usuarios",
        json={"nome": "C", "email": "c@demo.com.br", "senha": "segredo12345", "perfil": "operador"},
        headers=admin,
    ).json()

    cliente.patch(f"/api/usuarios/{novo['id']}", json={"senha": "outrasenha123"}, headers=admin)

    assert (
        cliente.post(
            "/api/auth/login", json={"email": "c@demo.com.br", "senha": "outrasenha123"}
        ).status_code
        == 200
    )
    assert (
        cliente.post(
            "/api/auth/login", json={"email": "c@demo.com.br", "senha": "segredo12345"}
        ).status_code
        == 401
    )


def test_supervisor_nao_lista_usuarios(cliente, autenticado, admin):
    """Cadastro de usuario e so do admin (§4)."""
    do_supervisor = autenticado(Perfil.supervisor)

    assert cliente.get("/api/usuarios", headers=do_supervisor).status_code == 403


# ---- licenca -----------------------------------------------------------


def test_ver_licenca_mostra_validade_sem_devolver_a_chave(cliente, admin):
    corpo = cliente.get("/api/licenca", headers=admin).json()

    assert corpo["instalada"] is True
    assert corpo["problema"] is None
    assert corpo["dias_restantes"] > 0
    assert "chave" not in corpo


def test_chave_invalida_e_recusada_antes_de_gravar(cliente, admin):
    """Gravar uma chave ruim derrubaria o login de todo mundo, inclusive de quem instala."""
    antes = cliente.get("/api/licenca", headers=admin).json()

    resposta = cliente.post("/api/licenca", json={"chave": "nao.e.um.jwt.assinado"}, headers=admin)

    assert resposta.status_code == 400
    assert cliente.get("/api/licenca", headers=admin).json()["jti"] == antes["jti"]


def test_instalar_a_mesma_licenca_duas_vezes_e_409(
    cliente, admin, chave_fornecedor, instalar_licenca
):
    from tests.api.conftest import assinar_licenca

    chave = assinar_licenca(chave_fornecedor, jti="t-2")

    assert cliente.post("/api/licenca", json={"chave": chave}, headers=admin).status_code == 201
    assert cliente.post("/api/licenca", json={"chave": chave}, headers=admin).status_code == 409


def test_supervisor_ve_a_licenca_mas_nao_instala(cliente, autenticado, admin):
    do_supervisor = autenticado(Perfil.supervisor)

    assert cliente.get("/api/licenca", headers=do_supervisor).status_code == 200
    assert (
        cliente.post("/api/licenca", json={"chave": "x" * 30}, headers=do_supervisor).status_code
        == 403
    )
