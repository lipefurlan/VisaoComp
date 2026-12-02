"""Ponte do QR fixo: um QR impresso no slide que sempre leva ao convite do momento.

Por que existe. O convite do celular (ADR-008) vale minutos e o endereco do
tunel muda a cada abertura, entao um QR gerado hoje esta morto amanha - e o QR
do slide e impresso UMA vez. A ponte separa as duas coisas:

    QR do slide -> detecta.<dominio>/banca         (fixo, na Netlify)
                -> <tunel do dia>/api/ponte        (302, reescrito por publicar_site.py)
                -> /celular?p=<projeto>&c=<convite novo>

A trava e a janela. `/api/ponte` nao tem login - quem escaneia e um professor
com o celular na mao - entao ela so emite convite enquanto um admin ou
supervisor deixou a demonstracao ABERTA, com hora para fechar. Fora da janela
ela responde "demonstracao encerrada" e nao emite nada. Sem isso, um QR
impresso viraria acesso permanente a quem tivesse uma foto do slide.

O que a janela NAO amplia: o convite emitido e o mesmo do ADR-008, que abre so
a predicao de um projeto, e vence junto com a janela.
"""

from __future__ import annotations

import html
from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, Query, status
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.playground import ESCOPO_CONVITE, SEGUNDOS_CONVITE_MAX
from app.api.projetos import _do_usuario
from app.config import obter_config
from app.core import tickets
from app.core.rbac import exigir_perfis, usuario_atual
from app.db import obter_sessao
from app.models.base import agora_utc
from app.models.projeto import Projeto
from app.models.usuario import Usuario
from app.schemas.playground import PonteSaida

roteador = APIRouter(tags=["playground"])

# Mesmo teto do convite: a janela nao pode prometer mais que o convite entrega.
MINUTOS_MAX = SEGUNDOS_CONVITE_MAX // 60
CAMINHO_FIXO = "/banca"

# A resposta muda conforme a janela: nem o celular nem um proxy podem guardar.
SEM_CACHE = {"Cache-Control": "no-store"}


def _utc(quando: datetime) -> datetime:
    """O SQLite devolve a data sem fuso, mesmo gravada com fuso."""
    return quando if quando.tzinfo else quando.replace(tzinfo=UTC)


def _restam_s(projeto: Projeto, agora: datetime) -> int:
    if projeto.ponte_aberta_ate is None:
        return 0
    return max(0, int((_utc(projeto.ponte_aberta_ate) - agora).total_seconds()))


def _saida(projeto: Projeto) -> PonteSaida:
    restam = _restam_s(projeto, agora_utc())
    site = obter_config().SITE_PUBLICO.rstrip("/")
    return PonteSaida(
        projeto_id=projeto.id,
        aberta=restam > 0,
        aberta_ate=_utc(projeto.ponte_aberta_ate) if restam > 0 else None,
        restam_s=restam,
        link_fixo=f"{site}{CAMINHO_FIXO}" if site else None,
    )


@roteador.get("/projetos/{projeto_id}/playground/ponte", response_model=PonteSaida)
def estado(
    projeto_id: int,
    sessao: Session = Depends(obter_sessao),
    usuario: Usuario = Depends(usuario_atual),
) -> PonteSaida:
    return _saida(_do_usuario(sessao, projeto_id, usuario))


@roteador.post("/projetos/{projeto_id}/playground/ponte", response_model=PonteSaida)
def abrir(
    projeto_id: int,
    minutos: int = Query(default=120, ge=5, le=MINUTOS_MAX),
    sessao: Session = Depends(obter_sessao),
    usuario: Usuario = Depends(exigir_perfis("admin", "supervisor")),
) -> PonteSaida:
    """Abre a demonstracao deste projeto e fecha a de qualquer outro da empresa.

    Um QR so leva a um lugar: se dois projetos ficassem abertos, quem escaneia
    cairia num deles sem saber qual. Abrir um fecha os outros.
    """
    projeto = _do_usuario(sessao, projeto_id, usuario)
    outros = sessao.scalars(
        select(Projeto).where(
            Projeto.empresa_id == projeto.empresa_id,
            Projeto.id != projeto.id,
            Projeto.ponte_aberta_ate.is_not(None),
        )
    ).all()
    for outro in outros:
        outro.ponte_aberta_ate = None
    projeto.ponte_aberta_ate = agora_utc() + timedelta(minutes=minutos)
    sessao.commit()
    return _saida(projeto)


@roteador.delete("/projetos/{projeto_id}/playground/ponte", response_model=PonteSaida)
def encerrar(
    projeto_id: int,
    sessao: Session = Depends(obter_sessao),
    usuario: Usuario = Depends(exigir_perfis("admin", "supervisor")),
) -> PonteSaida:
    """Fecha a janela. Convites ja emitidos seguem valendo ate vencer sozinhos:
    o ticket e assinado e nao tem lista de revogacao (ADR-008)."""
    projeto = _do_usuario(sessao, projeto_id, usuario)
    projeto.ponte_aberta_ate = None
    sessao.commit()
    return _saida(projeto)


@roteador.get("/ponte", include_in_schema=False)
def ponte(sessao: Session = Depends(obter_sessao)) -> Response:
    """Para onde o QR do slide aponta. Sem login, de proposito."""
    agora = agora_utc()
    abertos = sessao.scalars(
        select(Projeto)
        .where(Projeto.ponte_aberta_ate.is_not(None))
        .order_by(Projeto.ponte_aberta_ate.desc())
    ).all()
    # Com mais de uma empresa no mesmo servidor, vence a janela que fecha por
    # ultimo. Na instalacao do TCC ha uma empresa so; abrir ja fecha os outros
    # projetos dela.
    projeto = next((p for p in abertos if _restam_s(p, agora) > 0), None)
    if projeto is None:
        return _pagina_encerrada()

    # O convite vence junto com a janela, nunca depois dela.
    segundos = min(_restam_s(projeto, agora), SEGUNDOS_CONVITE_MAX)
    ticket = tickets.emitir(f"{ESCOPO_CONVITE}:{projeto.id}", segundos=segundos)
    return RedirectResponse(
        f"/celular?p={projeto.id}&c={ticket}",
        status_code=status.HTTP_302_FOUND,
        headers=SEM_CACHE,
    )


def _pagina_encerrada() -> HTMLResponse:
    """Pagina solta, sem o React: quem chega aqui nao tem login nem convite,
    e a SPA mandaria para a tela de entrar, que nao e o que a pessoa quer."""
    site = obter_config().SITE_PUBLICO.rstrip("/")
    volta = f'<p><a href="{html.escape(site)}">Conhecer o projeto</a></p>' if site else ""
    corpo = f"""<!doctype html>
<html lang="pt-BR"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Demonstração encerrada</title>
<style>
body{{margin:0;font-family:"Segoe UI",system-ui,sans-serif;background:#faf9f7;color:#14120f;
display:grid;place-items:center;min-height:100vh;padding:1.5rem;box-sizing:border-box}}
main{{max-width:24rem;text-align:center}}h1{{font-size:1.3rem;margin:0 0 .6rem}}
p{{color:#5c5852;line-height:1.5;margin:0 0 1rem}}a{{color:#2874aa}}
</style></head><body><main>
<h1>Demonstração encerrada</h1>
<p>Este QR code abre a câmera do celular contra o modelo treinado, mas só enquanto a
apresentação está acontecendo. Agora ela está fechada.</p>
{volta}
</main></body></html>"""
    return HTMLResponse(corpo, headers=SEM_CACHE)
