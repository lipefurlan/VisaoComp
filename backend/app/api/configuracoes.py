"""Cadastros: linhas, usuarios, licenca, e a edicao de cameras e regras (§6.10).

Por que este modulo existe tarde. A F5 criou camera e regra com POST e GET, e a
F6 previa a tela de Configuracoes que foi cortada. O corte deixou um beco sem
saida: a tela de Inspecao diz "Cadastre uma camera para comecar" e nao havia
onde cadastrar, nem pela interface nem - no caso de linha, usuario e licenca -
pela API.

Regras que valem para o modulo inteiro:

- Tudo filtra `empresa_id` do token, nunca do corpo (§16).
- Recurso de outra empresa responde 404, nao 403: um 403 confirmaria que o id
  existe.
- Nada e apagado de verdade. Linha, camera, regra e usuario tem `ativo`, porque
  sessoes de inspecao e eventos antigos apontam para eles - apagar reescreveria
  o historico, que e justamente o que o DETEKTA fazia de errado.
"""

from __future__ import annotations

from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.projetos import _do_usuario
from app.core import licenca as lic
from app.core.rbac import exigir_perfis, usuario_atual
from app.core.security import gerar_hash_senha
from app.db import obter_sessao
from app.models.inspecao import Camera, RegraSaida, SessaoInspecao, StatusInspecao
from app.models.licenca import Licenca
from app.models.linha import Linha
from app.models.usuario import Perfil, Usuario
from app.schemas.configuracoes import (
    CameraAtualizacao,
    LicencaDetalhe,
    LicencaEntrada,
    LinhaAtualizacao,
    LinhaEntrada,
    LinhaSaida,
    RegraAtualizacao,
    UsuarioAtualizacao,
    UsuarioDetalhe,
    UsuarioEntrada,
)
from app.schemas.inspecoes import CameraSaida
from app.schemas.inspecoes import RegraSaida as RegraSaidaSchema

roteador = APIRouter(tags=["configuracoes"])

SO_ADMIN = exigir_perfis("admin")
ADMIN_OU_SUPERVISOR = exigir_perfis("admin", "supervisor")


def _aplicar(alvo: object, dados: object) -> None:
    """Copia so os campos que vieram no PATCH.

    `exclude_unset` e o ponto: sem ele, um campo ausente viraria `None` e
    apagaria o valor gravado. `exclude_none` nao serve, porque ha campos que
    aceitam `None` como valor legitimo (linha_id, custo_unitario_nc).
    """
    for campo, valor in dados.model_dump(exclude_unset=True).items():
        setattr(alvo, campo, valor)


# ---- linhas ------------------------------------------------------------


def _linha_da_empresa(sessao: Session, linha_id: int, usuario: Usuario) -> Linha:
    linha = sessao.get(Linha, linha_id)
    if linha is None or linha.empresa_id != usuario.empresa_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Linha nao encontrada")
    return linha


@roteador.get("/linhas", response_model=list[LinhaSaida])
def listar_linhas(
    incluir_inativas: bool = False,
    sessao: Session = Depends(obter_sessao),
    usuario: Usuario = Depends(usuario_atual),
) -> list[Linha]:
    filtros = [Linha.empresa_id == usuario.empresa_id]
    if not incluir_inativas:
        filtros.append(Linha.ativo.is_(True))
    return list(sessao.scalars(select(Linha).where(*filtros).order_by(Linha.id)).all())


@roteador.post("/linhas", response_model=LinhaSaida, status_code=status.HTTP_201_CREATED)
def criar_linha(
    dados: LinhaEntrada,
    sessao: Session = Depends(obter_sessao),
    usuario: Usuario = Depends(ADMIN_OU_SUPERVISOR),
) -> Linha:
    linha = Linha(empresa_id=usuario.empresa_id, **dados.model_dump())
    sessao.add(linha)
    sessao.commit()
    return linha


@roteador.patch("/linhas/{linha_id}", response_model=LinhaSaida)
def atualizar_linha(
    linha_id: int,
    dados: LinhaAtualizacao,
    sessao: Session = Depends(obter_sessao),
    usuario: Usuario = Depends(ADMIN_OU_SUPERVISOR),
) -> Linha:
    linha = _linha_da_empresa(sessao, linha_id, usuario)
    _aplicar(linha, dados)
    sessao.commit()
    return linha


@roteador.delete("/linhas/{linha_id}", response_model=LinhaSaida)
def desativar_linha(
    linha_id: int,
    sessao: Session = Depends(obter_sessao),
    usuario: Usuario = Depends(ADMIN_OU_SUPERVISOR),
) -> Linha:
    """Desativa, nao apaga: sessoes de inspecao antigas apontam para a linha."""
    linha = _linha_da_empresa(sessao, linha_id, usuario)
    linha.ativo = False
    sessao.commit()
    return linha


# ---- cameras (complementa o que a F5 criou) ----------------------------


def _camera_da_empresa(sessao: Session, camera_id: int, usuario: Usuario) -> Camera:
    camera = sessao.get(Camera, camera_id)
    if camera is None or camera.empresa_id != usuario.empresa_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Camera nao encontrada")
    return camera


@roteador.patch("/cameras/{camera_id}", response_model=CameraSaida)
def atualizar_camera(
    camera_id: int,
    dados: CameraAtualizacao,
    sessao: Session = Depends(obter_sessao),
    usuario: Usuario = Depends(ADMIN_OU_SUPERVISOR),
) -> Camera:
    """Editar a fonte e o caso comum, nao a excecao.

    O indice USB da webcam externa muda entre boots do Windows (§11): a camera
    que era 1 vira 2 quando alguem pluga outra coisa. Sem esta rota, a saida
    seria apagar e recriar a camera - perdendo o vinculo com as sessoes.
    """
    camera = _camera_da_empresa(sessao, camera_id, usuario)
    trocou_fonte = dados.fonte is not None and dados.fonte != camera.fonte
    _aplicar(camera, dados)
    if trocou_fonte:
        # O teste anterior valia para a fonte ANTIGA. Manter o carimbo faria o
        # `run_demo.ps1` liberar a demonstracao com uma camera nunca testada.
        camera.testada_em = None
        camera.ultimo_teste_ok = None
    sessao.commit()
    return camera


@roteador.delete("/cameras/{camera_id}", response_model=CameraSaida)
def desativar_camera(
    camera_id: int,
    sessao: Session = Depends(obter_sessao),
    usuario: Usuario = Depends(ADMIN_OU_SUPERVISOR),
) -> Camera:
    camera = _camera_da_empresa(sessao, camera_id, usuario)
    ativa = sessao.scalars(
        select(SessaoInspecao)
        .where(SessaoInspecao.camera_id == camera.id, SessaoInspecao.status == StatusInspecao.ativa)
        .limit(1)
    ).first()
    if ativa is not None:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Ha uma inspecao em andamento nesta camera. Encerre a sessao antes.",
        )
    camera.ativo = False
    sessao.commit()
    return camera


# ---- regras de saida (complementa o que a F5 criou) --------------------


def _regra_da_empresa(sessao: Session, regra_id: int, usuario: Usuario) -> RegraSaida:
    """A regra nao tem `empresa_id`; ela pende do projeto.

    `RegraSaida` tambem nao tem relationship para `Projeto`, entao a checagem
    passa pelo `_do_usuario`, que e o mesmo caminho usado por "testar regra" na
    F5 - e que ja devolve 404 para projeto de outra empresa.
    """
    regra = sessao.get(RegraSaida, regra_id)
    if regra is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Regra nao encontrada")
    _do_usuario(sessao, regra.projeto_id, usuario)
    return regra


@roteador.patch("/regras/{regra_id}", response_model=RegraSaidaSchema)
def atualizar_regra(
    regra_id: int,
    dados: RegraAtualizacao,
    sessao: Session = Depends(obter_sessao),
    usuario: Usuario = Depends(ADMIN_OU_SUPERVISOR),
) -> RegraSaida:
    regra = _regra_da_empresa(sessao, regra_id, usuario)
    _aplicar(regra, dados)
    sessao.commit()
    return regra


@roteador.delete("/regras/{regra_id}", response_model=RegraSaidaSchema)
def desativar_regra(
    regra_id: int,
    sessao: Session = Depends(obter_sessao),
    usuario: Usuario = Depends(ADMIN_OU_SUPERVISOR),
) -> RegraSaida:
    regra = _regra_da_empresa(sessao, regra_id, usuario)
    regra.ativo = False
    sessao.commit()
    return regra


# ---- usuarios ----------------------------------------------------------


@roteador.get("/usuarios", response_model=list[UsuarioDetalhe])
def listar_usuarios(
    sessao: Session = Depends(obter_sessao), usuario: Usuario = Depends(SO_ADMIN)
) -> list[Usuario]:
    return list(
        sessao.scalars(
            select(Usuario).where(Usuario.empresa_id == usuario.empresa_id).order_by(Usuario.id)
        ).all()
    )


@roteador.post("/usuarios", response_model=UsuarioDetalhe, status_code=status.HTTP_201_CREATED)
def criar_usuario(
    dados: UsuarioEntrada,
    sessao: Session = Depends(obter_sessao),
    usuario: Usuario = Depends(SO_ADMIN),
) -> Usuario:
    novo = Usuario(
        empresa_id=usuario.empresa_id,
        nome=dados.nome,
        email=dados.email.strip().lower(),
        senha_hash=gerar_hash_senha(dados.senha),
        perfil=dados.perfil,
    )
    sessao.add(novo)
    try:
        sessao.commit()
    except IntegrityError as exc:
        sessao.rollback()
        # `email` e UNIQUE global, nao por empresa: a mensagem precisa dizer
        # isso, senao o admin fica tentando de novo achando que e engano.
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Ja existe um usuario com este e-mail."
        ) from exc
    return novo


@roteador.patch("/usuarios/{usuario_id}", response_model=UsuarioDetalhe)
def atualizar_usuario(
    usuario_id: int,
    dados: UsuarioAtualizacao,
    sessao: Session = Depends(obter_sessao),
    usuario: Usuario = Depends(SO_ADMIN),
) -> Usuario:
    alvo = sessao.get(Usuario, usuario_id)
    if alvo is None or alvo.empresa_id != usuario.empresa_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Usuario nao encontrado")

    # Ficar sem nenhum admin ativo tranca a empresa inteira para fora das
    # proprias configuracoes, e nao ha tela para desfazer.
    virando_inutil = (dados.ativo is False) or (
        dados.perfil is not None and dados.perfil is not Perfil.admin
    )
    if alvo.perfil is Perfil.admin and virando_inutil:
        outros = sessao.scalar(
            select(func.count(Usuario.id)).where(
                Usuario.empresa_id == usuario.empresa_id,
                Usuario.perfil == Perfil.admin,
                Usuario.ativo.is_(True),
                Usuario.id != alvo.id,
            )
        )
        if not outros:
            raise HTTPException(
                status.HTTP_409_CONFLICT,
                "Este e o ultimo administrador ativo. Promova outro antes de mudar este.",
            )

    campos = dados.model_dump(exclude_unset=True)
    senha = campos.pop("senha", None)
    for campo, valor in campos.items():
        setattr(alvo, campo, valor)
    if senha:
        alvo.senha_hash = gerar_hash_senha(senha)
    sessao.commit()
    return alvo


# ---- licenca -----------------------------------------------------------


@roteador.get("/licenca", response_model=LicencaDetalhe)
def ver_licenca(
    sessao: Session = Depends(obter_sessao), usuario: Usuario = Depends(usuario_atual)
) -> LicencaDetalhe:
    """Estado da licenca vigente, sem devolver a chave.

    Devolve 200 com `problema` preenchido quando a chave nao passa - e nao um
    erro. Quem abre esta tela esta justamente tentando entender o que ha de
    errado com a licenca.
    """
    registro = sessao.scalars(
        select(Licenca)
        .where(Licenca.empresa_id == usuario.empresa_id)
        .order_by(Licenca.expira_em.desc())
        .limit(1)
    ).first()
    if registro is None:
        return LicencaDetalhe(instalada=False, problema="Nenhuma licenca instalada.")

    try:
        verificada = lic.verificar(registro.chave)
    except lic.LicencaInvalida as exc:
        return LicencaDetalhe(
            instalada=True,
            jti=registro.jti,
            plano=registro.plano,
            emitida_em=registro.emitida_em,
            expira_em=registro.expira_em,
            problema=str(exc),
        )

    return LicencaDetalhe(
        instalada=True,
        empresa=verificada.empresa,
        plano=verificada.plano,
        jti=verificada.jti,
        emitida_em=verificada.emitida_em,
        expira_em=verificada.expira_em,
        dias_restantes=verificada.dias_restantes,
        em_carencia=verificada.em_carencia,
        max_cameras=verificada.max_cameras,
        max_projetos=verificada.max_projetos,
    )


@roteador.post("/licenca", response_model=LicencaDetalhe, status_code=status.HTTP_201_CREATED)
def instalar_licenca(
    dados: LicencaEntrada,
    sessao: Session = Depends(obter_sessao),
    usuario: Usuario = Depends(SO_ADMIN),
) -> LicencaDetalhe:
    """Instala uma chave nova.

    A chave e verificada ANTES de gravar: gravar uma chave invalida trocaria uma
    licenca boa por uma ruim e derrubaria o login de todo mundo, inclusive de
    quem esta instalando.
    """
    try:
        verificada = lic.verificar(dados.chave)
    except lic.LicencaInvalida as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, f"Chave recusada: {exc}") from exc

    ja_existe = sessao.scalars(select(Licenca).where(Licenca.jti == verificada.jti)).first()
    if ja_existe is not None:
        if ja_existe.empresa_id != usuario.empresa_id:
            # Chave de outra empresa: 404 pelo mesmo motivo de sempre - nao
            # confirmar a existencia de recurso alheio.
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Chave nao reconhecida.")
        raise HTTPException(status.HTTP_409_CONFLICT, "Esta licenca ja esta instalada.")

    sessao.add(
        Licenca(
            empresa_id=usuario.empresa_id,
            chave=dados.chave,
            jti=verificada.jti,
            plano=verificada.plano,
            modulos_json=verificada.modulos,
            max_cameras=verificada.max_cameras,
            max_projetos=verificada.max_projetos,
            emitida_em=verificada.emitida_em,
            expira_em=verificada.expira_em,
        )
    )
    sessao.commit()
    return LicencaDetalhe(
        instalada=True,
        empresa=verificada.empresa,
        plano=verificada.plano,
        jti=verificada.jti,
        emitida_em=verificada.emitida_em,
        expira_em=verificada.expira_em,
        dias_restantes=verificada.dias_restantes,
        em_carencia=verificada.em_carencia,
        max_cameras=verificada.max_cameras,
        max_projetos=verificada.max_projetos,
    )


@roteador.get("/sistema/relogio")
def relogio() -> dict[str, str]:
    """Hora do servidor, para a tela explicar carencia de licenca sem adivinhar."""
    return {"agora": datetime.now(UTC).isoformat()}
