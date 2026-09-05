"""Dashboard, historico e exportacao (§6.9, §3.2).

O DETEKTA tinha historico e cronograma SIMULADOS - tela bonita com dado
inventado. Aqui nenhuma tela mostra numero fabricado: se nao ha evento, a tela
diz que nao ha. As sessoes de demonstracao ficam marcadas `origem=demo` e podem
ser escondidas com um filtro, para a banca ver o numero real.
"""

from __future__ import annotations

import csv
import io
from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from sqlalchemy import Integer, func, select
from sqlalchemy.orm import Session

from app.core.rbac import usuario_atual
from app.db import obter_sessao
from app.models.inspecao import Evento, OrigemInspecao, SessaoInspecao
from app.models.linha import Linha
from app.models.usuario import Perfil, Usuario
from app.schemas.dashboard import DashboardSaida, SerieDia, SessaoResumo

roteador = APIRouter(tags=["gestao"])


def _janela(dias: int) -> datetime:
    return datetime.now(UTC) - timedelta(days=dias)


def _filtros_de_sessao(usuario: Usuario, linha_id: int | None, incluir_demo: bool):
    filtros = [SessaoInspecao.empresa_id == usuario.empresa_id]
    if linha_id is not None:
        filtros.append(SessaoInspecao.linha_id == linha_id)
    if not incluir_demo:
        filtros.append(SessaoInspecao.origem != OrigemInspecao.demo)
    # §4: o operador so ve as proprias sessoes.
    if usuario.perfil is Perfil.operador:
        filtros.append(SessaoInspecao.operador_id == usuario.id)
    return filtros


@roteador.get("/dashboard", response_model=DashboardSaida)
def dashboard(
    dias: int = Query(default=30, ge=1, le=365),
    linha_id: int | None = None,
    incluir_demo: bool = Query(
        default=False, description="Sessoes de demonstracao ficam fora por padrao"
    ),
    sessao: Session = Depends(obter_sessao),
    usuario: Usuario = Depends(usuario_atual),
) -> DashboardSaida:
    desde = _janela(dias)
    filtros = [
        *_filtros_de_sessao(usuario, linha_id, incluir_demo),
        SessaoInspecao.iniciada_em >= desde,
    ]

    sessoes = list(sessao.scalars(select(SessaoInspecao).where(*filtros)).all())
    ids = [s.id for s in sessoes]

    total_pecas = sum(s.total_pecas for s in sessoes)
    total_nc = sum(s.total_nc for s in sessoes)

    # Pareto por classe: qual defeito domina. Ordenado do maior para o menor,
    # porque a acao do supervisor comeca pelo topo da lista.
    pareto: dict[str, int] = {}
    if ids:
        linhas = sessao.execute(
            select(Evento.classe_nome, func.count(Evento.uuid))
            .where(Evento.sessao_id.in_(ids), Evento.nao_conforme.is_(True))
            .group_by(Evento.classe_nome)
            .order_by(func.count(Evento.uuid).desc())
        ).all()
        pareto = {nome or "sem classe": n for nome, n in linhas}

    # Serie por dia, para ver tendencia em vez de so o acumulado.
    serie: list[SerieDia] = []
    if ids:
        por_dia = sessao.execute(
            select(
                func.date(Evento.ts).label("dia"),
                func.count(Evento.uuid),
                func.sum(func.cast(Evento.nao_conforme, Integer)),
            )
            .where(Evento.sessao_id.in_(ids))
            .group_by("dia")
            .order_by("dia")
        ).all()
        serie = [
            SerieDia(dia=str(dia), pecas=int(pecas or 0), nao_conformes=int(nc or 0))
            for dia, pecas, nc in por_dia
        ]

    latencias = [s.latencia_decisao_p95_ms for s in sessoes if s.latencia_decisao_p95_ms]
    metas = dict(
        sessao.execute(
            select(Linha.id, Linha.meta_latencia_ms).where(Linha.empresa_id == usuario.empresa_id)
        ).all()
    )
    meta = metas.get(linha_id) if linha_id else (min(metas.values()) if metas else None)

    return DashboardSaida(
        dias=dias,
        total_sessoes=len(sessoes),
        total_pecas=total_pecas,
        total_nc=total_nc,
        # Taxa de NC e o KPI que o §3.2 pede: numero absoluto sozinho nao compara
        # turnos de volumes diferentes.
        taxa_nc_pct=round(100 * total_nc / total_pecas, 2) if total_pecas else 0.0,
        total_indeterminadas=sum(s.total_indeterminadas for s in sessoes),
        pareto_classes=pareto,
        serie=serie,
        sinais_emitidos=sum(s.sinais_emitidos for s in sessoes),
        sinais_falhos=sum(s.sinais_falhos for s in sessoes),
        latencia_p95_pior_ms=max(latencias) if latencias else None,
        meta_latencia_ms=meta,
        fps_min=min((s.fps_min for s in sessoes if s.fps_min), default=None),
    )


@roteador.get("/sessoes", response_model=list[SessaoResumo])
def historico(
    dias: int = Query(default=30, ge=1, le=365),
    linha_id: int | None = None,
    incluir_demo: bool = False,
    sessao: Session = Depends(obter_sessao),
    usuario: Usuario = Depends(usuario_atual),
) -> list[SessaoInspecao]:
    filtros = [
        *_filtros_de_sessao(usuario, linha_id, incluir_demo),
        SessaoInspecao.iniciada_em >= _janela(dias),
    ]
    return list(
        sessao.scalars(
            select(SessaoInspecao).where(*filtros).order_by(SessaoInspecao.iniciada_em.desc())
        ).all()
    )


@roteador.get("/exportacoes/eventos.csv")
def exportar_eventos(
    dias: int = Query(default=30, ge=1, le=365),
    incluir_demo: bool = False,
    sessao: Session = Depends(obter_sessao),
    usuario: Usuario = Depends(usuario_atual),
) -> StreamingResponse:
    """CSV que abre no Excel: separador `;` e BOM UTF-8.

    Sem o BOM o Excel em portugues le "nao conforme" com acento quebrado, e sem
    o `;` ele joga tudo numa coluna so - as duas coisas fazem o usuario achar
    que a exportacao esta com defeito.
    """
    filtros = [
        *_filtros_de_sessao(usuario, None, incluir_demo),
        SessaoInspecao.iniciada_em >= _janela(dias),
    ]
    linhas = sessao.execute(
        select(Evento, SessaoInspecao)
        .join(SessaoInspecao, SessaoInspecao.id == Evento.sessao_id)
        .where(*filtros)
        .order_by(Evento.ts.desc())
    ).all()

    buffer = io.StringIO()
    escritor = csv.writer(buffer, delimiter=";")
    escritor.writerow(
        [
            "evento",
            "sessao",
            "data_hora",
            "peca",
            "veredito",
            "classe",
            "nao_conforme",
            "confianca_nc",
            "fracao_nc",
            "frames",
            "tempo_resposta_ms",
            "latencia_frame_ms",
            "sinal_enviado",
        ]
    )
    for evento, registro in linhas:
        escritor.writerow(
            [
                evento.uuid,
                registro.id,
                evento.ts.strftime("%d/%m/%Y %H:%M:%S"),
                evento.track_id,
                evento.veredito,
                evento.classe_nome or "",
                "sim" if evento.nao_conforme else "nao",
                _decimal(evento.conf_max_nc),
                _decimal(evento.fracao_nc),
                evento.frames,
                _decimal(evento.latencia_decisao_ms, 1),
                _decimal(evento.latencia_frame_ms, 1),
                "sim" if evento.sinal_enviado else "nao",
            ]
        )

    conteudo = "﻿" + buffer.getvalue()
    return StreamingResponse(
        io.BytesIO(conteudo.encode("utf-8")),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="eventos.csv"'},
    )


def _decimal(valor: float | None, casas: int = 4) -> str:
    """Virgula decimal: o Excel em pt-BR nao reconhece ponto como separador."""
    return "" if valor is None else f"{valor:.{casas}f}".replace(".", ",")
