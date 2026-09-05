"""Projetos, classes, sessoes de captura, galeria e importacao (§6.1, §6.2, §8).

Toda consulta filtra `empresa_id` do token - nunca um `empresa_id` do corpo (§16).
"""

from __future__ import annotations

import re
import tempfile
import unicodedata
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.core import tickets
from app.core.rbac import exigir_perfis, usuario_atual
from app.core.storage import dentro_das_raizes_de_import, preparar_projeto
from app.db import obter_sessao
from app.models.classe import Classe
from app.models.imagem import Anotacao, Imagem, StatusImagem
from app.models.projeto import Projeto
from app.models.sessao import SessaoCaptura
from app.models.usuario import Usuario
from app.schemas.projetos import (
    ImagemSaida,
    ImportarEntrada,
    MetaCaptura,
    PaginaImagens,
    ProjetoDetalhe,
    ProjetoEntrada,
    ProjetoSaida,
    RelatorioImportacao,
    ResumoCaptura,
    SessaoSaida,
)
from app.services.consultas import contar_caixas
from app.services.importacao import (
    ClassesDivergentes,
    ImportacaoInvalida,
    extrair_zip,
    importar_pasta,
)

roteador = APIRouter(prefix="/projetos", tags=["projetos"])


def _slug(texto: str) -> str:
    sem_acento = "".join(
        c for c in unicodedata.normalize("NFD", texto) if not unicodedata.combining(c)
    )
    return re.sub(r"[^a-z0-9]+", "-", sem_acento.lower()).strip("-")[:60] or "projeto"


def _do_usuario(sessao: Session, projeto_id: int, usuario: Usuario) -> Projeto:
    """Carrega o projeto ou 404. Recurso de outra empresa e 404, nao 403: um 403
    confirmaria que o id existe (§16)."""
    projeto = sessao.scalars(
        select(Projeto)
        .where(Projeto.id == projeto_id, Projeto.empresa_id == usuario.empresa_id)
        .options(selectinload(Projeto.classes))
    ).first()
    if projeto is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Projeto nao encontrado")
    return projeto


@roteador.get("", response_model=list[ProjetoSaida])
def listar(
    sessao: Session = Depends(obter_sessao), usuario: Usuario = Depends(usuario_atual)
) -> list[Projeto]:
    return list(
        sessao.scalars(
            select(Projeto)
            .where(Projeto.empresa_id == usuario.empresa_id)
            .order_by(Projeto.criado_em.desc())
        ).all()
    )


@roteador.post("", response_model=ProjetoSaida, status_code=status.HTTP_201_CREATED)
def criar(
    dados: ProjetoEntrada,
    sessao: Session = Depends(obter_sessao),
    usuario: Usuario = Depends(exigir_perfis("admin", "supervisor")),
) -> Projeto:
    slug = _slug(dados.nome)
    ja_existe = sessao.scalars(
        select(Projeto).where(Projeto.empresa_id == usuario.empresa_id, Projeto.slug == slug)
    ).first()
    if ja_existe:
        raise HTTPException(status.HTTP_409_CONFLICT, f"Ja existe um projeto '{dados.nome}'")

    projeto = Projeto(
        empresa_id=usuario.empresa_id, nome=dados.nome, slug=slug, descricao=dados.descricao
    )
    sessao.add(projeto)
    sessao.commit()
    preparar_projeto(usuario.empresa.slug, projeto.slug)
    return projeto


@roteador.get("/{projeto_id}", response_model=ProjetoDetalhe)
def detalhar(
    projeto_id: int,
    sessao: Session = Depends(obter_sessao),
    usuario: Usuario = Depends(usuario_atual),
) -> ProjetoDetalhe:
    projeto = _do_usuario(sessao, projeto_id, usuario)
    return ProjetoDetalhe(
        **ProjetoSaida.model_validate(projeto).model_dump(),
        classes=projeto.classes,
        total_imagens=sessao.scalar(
            select(func.count(Imagem.id)).where(Imagem.projeto_id == projeto.id)
        )
        or 0,
        total_sessoes=sessao.scalar(
            select(func.count(SessaoCaptura.id)).where(SessaoCaptura.projeto_id == projeto.id)
        )
        or 0,
    )


@roteador.get("/{projeto_id}/resumo", response_model=ResumoCaptura)
def resumo(
    projeto_id: int,
    sessao: Session = Depends(obter_sessao),
    usuario: Usuario = Depends(usuario_atual),
) -> ResumoCaptura:
    """Estado da coleta contra as metas do guia de captura (ADR-006).

    Existe porque quem vai fotografar nao e quem conhece o plano. Sem ver o
    numero real ao lado da meta, a campanha volta com 200 fotos da mesma cena -
    e ai o split por sessao recusa, tarde demais para refazer.
    """
    projeto = _do_usuario(sessao, projeto_id, usuario)

    sessoes = list(
        sessao.scalars(select(SessaoCaptura).where(SessaoCaptura.projeto_id == projeto.id)).all()
    )
    por_sessao = dict(
        sessao.execute(
            select(SessaoCaptura.nome, func.count(Imagem.id))
            .outerjoin(Imagem, Imagem.sessao_id == SessaoCaptura.id)
            .where(SessaoCaptura.projeto_id == projeto.id)
            .group_by(SessaoCaptura.id)
        ).all()
    )
    total = sum(por_sessao.values())
    cenas = len({s.chave_cena for s in sessoes}) if sessoes else 0

    por_classe = dict(
        sessao.execute(
            select(Classe.nome, func.count(Anotacao.id))
            .outerjoin(Anotacao, Anotacao.classe_id == Classe.id)
            .where(Classe.projeto_id == projeto.id)
            .group_by(Classe.id)
        ).all()
    )
    sem_rotulo = (
        sessao.scalar(
            select(func.count(Imagem.id)).where(
                Imagem.projeto_id == projeto.id, Imagem.status == StatusImagem.sem_rotulo
            )
        )
        or 0
    )

    metas = [
        MetaCaptura(
            chave="imagens",
            rotulo="Pelo menos 270 fotos",
            porque=(
                "Abaixo disso o modelo decora as fotos em vez de aprender a peca, e a "
                "metrica sobe sem o desempenho subir junto."
            ),
            alvo=270,
            atual=total,
            atingida=total >= 270,
        ),
        MetaCaptura(
            chave="cenas",
            rotulo="Pelo menos 3 cenas diferentes",
            porque=(
                "Cena e a combinacao dia + camera + local. Duas cenas sao o minimo para "
                "separar treino de validacao sem vazamento; a terceira permite congelar "
                "uma so para o teste final."
            ),
            alvo=3,
            atual=cenas,
            atingida=cenas >= 3,
        ),
        MetaCaptura(
            chave="sessoes",
            rotulo="Pelo menos 4 sessoes de captura",
            porque=(
                "Cada sessao deve ter 40 a 60 fotos. Varias sessoes menores valem mais que "
                "uma sessao grande: e a variacao ENTRE elas que ensina."
            ),
            alvo=4,
            atual=len(sessoes),
            atingida=len(sessoes) >= 4,
        ),
    ]

    alertas: list[str] = []
    if total and cenas < 2:
        alertas.append(
            "Todas as fotos sao da mesma cena. O split por sessao vai recusar, e so sobra o "
            "aleatorio - que produz um numero que nao se pode citar na monografia."
        )
    total_caixas = sum(por_classe.values())
    for nome, n in por_classe.items():
        if n == 0:
            alertas.append(f"A classe '{nome}' ainda nao tem nenhuma caixa.")
        elif total_caixas and n / total_caixas < 0.15:
            alertas.append(
                f"A classe '{nome}' tem {n} de {total_caixas} caixas (menos de 15%). "
                "Fotografe mais pecas nessa condicao."
            )
    if sem_rotulo:
        alertas.append(f"{sem_rotulo} imagens ainda sem rotulo - elas nao entram no treino.")

    return ResumoCaptura(
        total_imagens=total,
        total_sessoes=len(sessoes),
        cenas_distintas=cenas,
        imagens_por_sessao=por_sessao,
        caixas_por_classe=por_classe,
        sem_rotulo=sem_rotulo,
        metas=metas,
        alertas=alertas,
    )


@roteador.get("/{projeto_id}/sessoes", response_model=list[SessaoSaida])
def listar_sessoes(
    projeto_id: int,
    sessao: Session = Depends(obter_sessao),
    usuario: Usuario = Depends(usuario_atual),
) -> list[SessaoSaida]:
    projeto = _do_usuario(sessao, projeto_id, usuario)
    linhas = sessao.execute(
        select(SessaoCaptura, func.count(Imagem.id))
        .outerjoin(Imagem, Imagem.sessao_id == SessaoCaptura.id)
        .where(SessaoCaptura.projeto_id == projeto.id)
        .group_by(SessaoCaptura.id)
        .order_by(
            SessaoCaptura.capturado_em.is_(None),
            SessaoCaptura.capturado_em,
            SessaoCaptura.id,
        )
    ).all()
    return [
        SessaoSaida(
            id=s.id,
            nome=s.nome,
            origem=s.origem.value,
            local=s.local,
            iluminacao=s.iluminacao,
            capturado_em=s.capturado_em,
            total_imagens=n,
        )
        for s, n in linhas
    ]


@roteador.get("/{projeto_id}/imagens", response_model=PaginaImagens)
def listar_imagens(
    projeto_id: int,
    sessao_id: int | None = None,
    status_filtro: StatusImagem | None = Query(default=None, alias="status"),
    pagina: int = Query(default=1, ge=1),
    por_pagina: int = Query(default=60, ge=1, le=200),
    sessao: Session = Depends(obter_sessao),
    usuario: Usuario = Depends(usuario_atual),
) -> PaginaImagens:
    projeto = _do_usuario(sessao, projeto_id, usuario)

    filtros = [Imagem.projeto_id == projeto.id]
    if sessao_id is not None:
        filtros.append(Imagem.sessao_id == sessao_id)
    if status_filtro is not None:
        filtros.append(Imagem.status == status_filtro)

    total = sessao.scalar(select(func.count(Imagem.id)).where(*filtros)) or 0
    imagens = list(
        sessao.scalars(
            select(Imagem)
            .where(*filtros)
            .order_by(Imagem.capturado_em.is_(None), Imagem.capturado_em, Imagem.id)
            .offset((pagina - 1) * por_pagina)
            .limit(por_pagina)
        ).all()
    )
    caixas = contar_caixas(sessao, [i.id for i in imagens])

    return PaginaImagens(
        total=total,
        pagina=pagina,
        por_pagina=por_pagina,
        ticket=tickets.emitir(f"projeto:{projeto.id}"),
        itens=[
            ImagemSaida(
                id=i.id,
                sessao_id=i.sessao_id,
                nome_original=i.nome_original,
                largura=i.largura,
                altura=i.altura,
                status=i.status.value,
                sem_objetos=i.sem_objetos,
                capturado_em=i.capturado_em,
                total_caixas=caixas.get(i.id, 0),
                arquivo=i.arquivo,
                thumb=i.thumb,
            )
            for i in imagens
        ],
    )


@roteador.post("/{projeto_id}/imagens/importar", response_model=RelatorioImportacao)
def importar(
    projeto_id: int,
    dados: ImportarEntrada,
    sessao: Session = Depends(obter_sessao),
    usuario: Usuario = Depends(exigir_perfis("admin", "supervisor")),
) -> RelatorioImportacao:
    projeto = _do_usuario(sessao, projeto_id, usuario)
    origem = Path(dados.caminho)

    # §16: import de caminho local so sob IMPORT_ROOTS - nunca caminho arbitrario.
    if not dentro_das_raizes_de_import(origem):
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            "Caminho fora das pastas autorizadas em IMPORT_ROOTS no .env",
        )
    if not origem.exists():
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"Caminho nao encontrado: {origem}")

    pasta_destino = preparar_projeto(usuario.empresa.slug, projeto.slug)

    try:
        if origem.is_file() and origem.suffix.lower() == ".zip":
            with tempfile.TemporaryDirectory(prefix="visaocomp-import-") as temporaria:
                raiz = extrair_zip(origem, Path(temporaria))
                relatorio = importar_pasta(
                    sessao,
                    projeto,
                    raiz,
                    pasta_projeto=pasta_destino,
                    nome_sessao_unica=dados.nome_sessao_unica,
                )
        elif origem.is_dir():
            relatorio = importar_pasta(
                sessao,
                projeto,
                origem,
                pasta_projeto=pasta_destino,
                nome_sessao_unica=dados.nome_sessao_unica,
            )
        else:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "Informe uma pasta ou um arquivo .zip")
    except ClassesDivergentes as exc:
        # 409: nao e erro de digitacao, e um conflito que a UI resolve com o
        # dialogo de mapeamento de classes (§6.2).
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc
    except ImportacaoInvalida as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc

    sessao.commit()
    return RelatorioImportacao(**relatorio.__dict__)
