"""Convite de acesso: quem recebe cria a propria conta na empresa (ADR-011).

Para que existe. Na banca, os professores precisam entrar na plataforma. As
alternativas eram piores: passar a senha do admin no telao (irrevogavel, e abre
tudo), ou o Felipe cadastrar um por um na hora (nao da tempo, e ninguem sabe o
e-mail de ninguem).

Com o convite, ele mostra um QR no telao, cada professor abre no proprio
aparelho, escolhe nome e senha, e entra. A conta e dele, com o nome dele, e o
historico registra quem fez o que.

Tres travas, e cada uma existe por um motivo:

1. **O perfil vem do convite, nunca do corpo do pedido.** Quem se cadastra nao
   escolhe ser admin. O escopo assinado carrega `operador`, e e so isso que a
   rota cria. Se o cliente mandar `perfil` no JSON, e ignorado - o schema nem
   tem o campo.
2. **Validade curta, escolhida na hora.** O tunel e publico: quem tiver o link
   entra. Um convite que vale para sempre e uma senha compartilhada com o mundo.
3. **`empresa_id` viaja na URL, nao no ticket.** E o mesmo desenho do convite do
   celular: o `tickets.py` assina `escopo + validade` e o escopo nao viaja, entao
   quem valida precisa saber qual e. Trocar o id na URL invalida a assinatura.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.auth import _licenca_vigente
from app.config import obter_config
from app.core import tickets
from app.core.rbac import exigir_perfis
from app.core.security import criar_token_acesso, gerar_hash_senha
from app.db import obter_sessao
from app.models.base import agora_utc
from app.models.empresa import Empresa
from app.models.usuario import Perfil, Usuario
from app.schemas.auth import (
    ConviteAcessoSaida,
    LicencaSaida,
    LoginSaida,
    RegistroEntrada,
    UsuarioSaida,
)

roteador = APIRouter(tags=["auth"])

# O perfil que o convite concede. Fixo de proposito: nao e parametro da rota
# nem do corpo, para nao existir caminho que crie um admin por convite.
PERFIL_CONVIDADO = Perfil.operador

SEGUNDOS_MAX = 8 * 60 * 60


def _escopo(empresa_id: int) -> str:
    return f"acesso:{empresa_id}:{PERFIL_CONVIDADO.value}"


@roteador.post("/convites-acesso", response_model=ConviteAcessoSaida)
def emitir(
    minutos: int = Query(default=120, ge=5, le=SEGUNDOS_MAX // 60),
    destino: str = Query(default="/inspecao", description="Tela em que a pessoa cai ao entrar"),
    usuario: Usuario = Depends(exigir_perfis("admin", "supervisor")),
) -> ConviteAcessoSaida:
    if not destino.startswith("/") or destino.startswith("//"):
        # `//outro.site` e uma URL absoluta disfarcada de caminho: viraria um
        # redirecionamento aberto a partir de um endereco que a banca confia.
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Destino invalido")

    segundos = min(minutos * 60, SEGUNDOS_MAX)
    ticket = tickets.emitir(_escopo(usuario.empresa_id), segundos=segundos)
    return ConviteAcessoSaida(
        empresa_id=usuario.empresa_id,
        ticket=ticket,
        expira_em_s=segundos,
        perfil=PERFIL_CONVIDADO.value,
        caminho=f"/entrar?e={usuario.empresa_id}&c={ticket}&d={destino}",
    )


@roteador.post("/auth/registrar", response_model=LoginSaida, status_code=status.HTTP_201_CREATED)
def registrar(dados: RegistroEntrada, sessao: Session = Depends(obter_sessao)) -> LoginSaida:
    """Cria a conta e ja devolve o login, para nao pedir a senha duas vezes."""
    if not tickets.verificar(dados.convite, _escopo(dados.empresa_id)):
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED,
            "Convite invalido ou expirado. Peca um novo QR code.",
        )

    empresa = sessao.get(Empresa, dados.empresa_id)
    if empresa is None or not empresa.ativo:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Empresa nao encontrada")

    # A licenca e conferida ANTES de criar a conta: sem ela o login seria
    # recusado logo em seguida, e a pessoa ficaria com uma conta inutil e um
    # e-mail queimado (o campo e UNIQUE global).
    licenca = _licenca_vigente(sessao, empresa.id)

    email = dados.email.strip().lower()
    ja_existe = sessao.scalars(select(Usuario).where(Usuario.email == email)).first()
    if ja_existe is not None:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Ja existe uma conta com este e-mail. Entre pela tela de login.",
        )

    novo = Usuario(
        empresa_id=empresa.id,
        nome=dados.nome.strip(),
        email=email,
        senha_hash=gerar_hash_senha(dados.senha),
        perfil=PERFIL_CONVIDADO,
        ultimo_login=agora_utc(),
    )
    sessao.add(novo)
    try:
        sessao.commit()
    except IntegrityError as exc:
        # Duas pessoas com o mesmo e-mail apertando ao mesmo tempo: o UNIQUE do
        # banco e quem decide, e a checagem acima e so para a mensagem boa.
        sessao.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Ja existe uma conta com este e-mail."
        ) from exc

    return LoginSaida(
        access_token=criar_token_acesso(
            usuario_id=novo.id, empresa_id=novo.empresa_id, perfil=novo.perfil.value
        ),
        expira_em_horas=obter_config().ACCESS_TOKEN_HOURS,
        usuario=UsuarioSaida.model_validate(novo),
        licenca=LicencaSaida(
            plano=licenca.plano,
            expira_em=licenca.expira_em,
            dias_restantes=licenca.dias_restantes,
            em_carencia=licenca.em_carencia,
        ),
    )
