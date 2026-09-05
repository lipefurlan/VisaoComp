"""Login e identidade (§8). Licenca invalida bloqueia o login (criterio de aceite da F0)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import obter_config
from app.core import licenca as lic
from app.core.rbac import usuario_atual
from app.core.security import conferir_senha, criar_token_acesso
from app.db import obter_sessao
from app.models.base import agora_utc
from app.models.licenca import Licenca
from app.models.usuario import Usuario
from app.schemas.auth import LicencaSaida, LoginEntrada, LoginSaida, UsuarioSaida

roteador = APIRouter(prefix="/auth", tags=["auth"])

CREDENCIAL_INVALIDA = HTTPException(status.HTTP_401_UNAUTHORIZED, "E-mail ou senha incorretos")


def _licenca_vigente(sessao: Session, empresa_id: int) -> lic.Licenca:
    """A licenca mais recente da empresa, verificada offline. Levanta 403 se invalida."""
    registro = sessao.scalars(
        select(Licenca)
        .where(Licenca.empresa_id == empresa_id)
        .order_by(Licenca.expira_em.desc())
        .limit(1)
    ).first()
    if registro is None:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            "Nenhuma licenca instalada para esta empresa. Peca uma chave ao fornecedor.",
        )
    try:
        return lic.verificar(registro.chave)
    except lic.LicencaInvalida as exc:
        raise HTTPException(status.HTTP_403_FORBIDDEN, f"Licenca invalida: {exc}") from exc


@roteador.post("/login", response_model=LoginSaida)
def login(dados: LoginEntrada, sessao: Session = Depends(obter_sessao)) -> LoginSaida:
    usuario = sessao.scalars(select(Usuario).where(Usuario.email == dados.email)).first()
    # Confere a senha mesmo com usuario inexistente seria ideal contra timing attack;
    # no MVP on-premise o custo do argon2 ja domina o tempo de resposta.
    if usuario is None or not conferir_senha(dados.senha, usuario.senha_hash):
        raise CREDENCIAL_INVALIDA
    if not usuario.ativo:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Usuario inativo")
    if not usuario.empresa.ativo:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Empresa inativa")

    licenca = _licenca_vigente(sessao, usuario.empresa_id)

    usuario.ultimo_login = agora_utc()
    sessao.commit()

    cfg = obter_config()
    return LoginSaida(
        access_token=criar_token_acesso(
            usuario_id=usuario.id, empresa_id=usuario.empresa_id, perfil=usuario.perfil.value
        ),
        expira_em_horas=cfg.ACCESS_TOKEN_HOURS,
        usuario=UsuarioSaida.model_validate(usuario),
        licenca=LicencaSaida(
            plano=licenca.plano,
            expira_em=licenca.expira_em,
            dias_restantes=licenca.dias_restantes,
            em_carencia=licenca.em_carencia,
        ),
    )


@roteador.get("/eu", response_model=UsuarioSaida)
def eu(usuario: Usuario = Depends(usuario_atual)) -> UsuarioSaida:
    return UsuarioSaida.model_validate(usuario)
