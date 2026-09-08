"""Classes, caixas e export YOLO (§6.1, §6.3, §8).

No escopo M-nucleo (ADR-001) o editor react-konva ficou de fora: a rotulagem
acontece no Label Studio 1.20 ja instalado, e volta pela importacao. Estes
endpoints existem para os dois caminhos - o do editor futuro e o do fallback.
"""

from __future__ import annotations

import io
import zipfile

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.projetos import _do_usuario
from app.core.rbac import exigir_perfis, usuario_atual
from app.core.storage import absoluto
from app.db import obter_sessao
from app.models.classe import PALETA_PADRAO, Classe
from app.models.imagem import Anotacao, Imagem
from app.models.usuario import Usuario
from app.schemas.projetos import ClasseSaida
from app.schemas.rotulagem import (
    AnotacoesEntrada,
    AnotacoesSaida,
    CaixaSaida,
    ClasseEntrada,
)
from app.services import anotacoes as servico
from app.services.yolo import Caixa, escrever_caixas, normalizado_para_px

roteador = APIRouter(tags=["rotulagem"])


# ---- classes ----------------------------------------------------------


@roteador.post(
    "/projetos/{projeto_id}/classes",
    response_model=ClasseSaida,
    status_code=status.HTTP_201_CREATED,
)
def criar_classe(
    projeto_id: int,
    dados: ClasseEntrada,
    sessao: Session = Depends(obter_sessao),
    usuario: Usuario = Depends(exigir_perfis("admin", "supervisor")),
) -> Classe:
    projeto = _do_usuario(sessao, projeto_id, usuario)
    if any(c.nome.lower() == dados.nome.lower() for c in projeto.classes):
        raise HTTPException(status.HTTP_409_CONFLICT, f"Ja existe a classe '{dados.nome}'")

    # `is None`, nunca `or`: o primeiro `class_id` e ZERO, e em Python
    # `0 or -1` devolve -1 porque zero e falso. Com isso a SEGUNDA classe de
    # qualquer projeto recalculava class_id=0 e batia na primeira -
    # `UNIQUE(projeto_id, class_id)` recusava e a tela mostrava 500.
    maior = sessao.scalar(select(func.max(Classe.class_id)).where(Classe.projeto_id == projeto.id))
    proximo = 0 if maior is None else maior + 1
    classe = Classe(
        projeto_id=projeto.id,
        class_id=proximo,
        nome=dados.nome,
        cor=dados.cor or PALETA_PADRAO[proximo % len(PALETA_PADRAO)],
        eh_defeito=dados.eh_defeito,
        ordem=proximo,
    )
    sessao.add(classe)
    sessao.commit()
    servico.regravar_classes(usuario.empresa.slug, projeto)
    return classe


@roteador.patch("/projetos/{projeto_id}/classes/{classe_id}", response_model=ClasseSaida)
def editar_classe(
    projeto_id: int,
    classe_id: int,
    dados: ClasseEntrada,
    sessao: Session = Depends(obter_sessao),
    usuario: Usuario = Depends(exigir_perfis("admin", "supervisor")),
) -> Classe:
    """Renomear NAO muda o `class_id` (§6.1): os `.txt` continuam validos."""
    projeto = _do_usuario(sessao, projeto_id, usuario)
    classe = next((c for c in projeto.classes if c.id == classe_id), None)
    if classe is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Classe nao encontrada")

    classe.nome = dados.nome
    classe.eh_defeito = dados.eh_defeito
    if dados.cor:
        classe.cor = dados.cor
    sessao.commit()
    servico.regravar_classes(usuario.empresa.slug, projeto)
    return classe


@roteador.delete("/projetos/{projeto_id}/classes/{classe_id}")
def remover_classe(
    projeto_id: int,
    classe_id: int,
    confirmar: bool = False,
    sessao: Session = Depends(obter_sessao),
    usuario: Usuario = Depends(exigir_perfis("admin", "supervisor")),
) -> dict:
    projeto = _do_usuario(sessao, projeto_id, usuario)
    classe = next((c for c in projeto.classes if c.id == classe_id), None)
    if classe is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Classe nao encontrada")

    n_caixas = (
        sessao.scalar(select(func.count(Anotacao.id)).where(Anotacao.classe_id == classe.id)) or 0
    )
    if n_caixas and not confirmar:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"A classe '{classe.nome}' tem {n_caixas} caixas. Elas serao apagadas e "
            "os indices das outras classes serao remapeados. Repita com confirmar=true.",
        )

    remapeadas = servico.remapear_apos_remocao(sessao, projeto, classe)
    sessao.commit()
    sessao.refresh(projeto)
    regravadas = servico.regravar_tudo(sessao, usuario.empresa.slug, projeto)
    return {
        "removida": classe_id,
        "caixas_apagadas": n_caixas,
        "classes_remapeadas": remapeadas,
        "labels_regravados": regravadas,
    }


# ---- caixas -----------------------------------------------------------


def _imagem_do_usuario(sessao: Session, imagem_id: int, usuario: Usuario) -> Imagem:
    imagem = sessao.get(Imagem, imagem_id)
    if imagem is None or imagem.projeto.empresa_id != usuario.empresa_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Imagem nao encontrada")
    return imagem


@roteador.get("/imagens/{imagem_id}/anotacoes", response_model=AnotacoesSaida)
def ler_anotacoes(
    imagem_id: int,
    sessao: Session = Depends(obter_sessao),
    usuario: Usuario = Depends(usuario_atual),
) -> AnotacoesSaida:
    imagem = _imagem_do_usuario(sessao, imagem_id, usuario)
    return AnotacoesSaida(
        imagem_id=imagem.id,
        largura=imagem.largura,
        altura=imagem.altura,
        status=imagem.status.value,
        sem_objetos=imagem.sem_objetos,
        caixas=[
            CaixaSaida(
                id=a.id,
                classe_id=a.classe_id,
                origem=a.origem.value,
                conf=a.conf,
                **dict(
                    zip(
                        ("x1", "y1", "x2", "y2"),
                        normalizado_para_px(
                            a.xc,
                            a.yc,
                            a.w,
                            a.h,
                            largura=imagem.largura,
                            altura=imagem.altura,
                        ),
                        strict=True,
                    )
                ),
            )
            for a in imagem.anotacoes
        ],
    )


@roteador.put("/imagens/{imagem_id}/anotacoes", response_model=AnotacoesSaida)
def salvar_anotacoes(
    imagem_id: int,
    dados: AnotacoesEntrada,
    sessao: Session = Depends(obter_sessao),
    usuario: Usuario = Depends(exigir_perfis("admin", "supervisor")),
) -> AnotacoesSaida:
    imagem = _imagem_do_usuario(sessao, imagem_id, usuario)
    try:
        servico.salvar_caixas(
            sessao,
            imagem,
            [
                servico.CaixaEntrada(
                    classe_id=c.classe_id,
                    x1=c.x1,
                    y1=c.y1,
                    x2=c.x2,
                    y2=c.y2,
                    normalizada=dados.normalizadas,
                )
                for c in dados.caixas
            ],
            sem_objetos=dados.sem_objetos,
        )
    except servico.AnotacaoInvalida as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc)) from exc

    sessao.commit()
    servico.regravar_label(sessao, usuario.empresa.slug, imagem.projeto, imagem)
    return ler_anotacoes(imagem_id, sessao, usuario)


# ---- export -----------------------------------------------------------


@roteador.get("/projetos/{projeto_id}/export.zip")
def exportar(
    projeto_id: int,
    sessao: Session = Depends(obter_sessao),
    usuario: Usuario = Depends(usuario_atual),
) -> StreamingResponse:
    """Export YOLO no formato exato do Label Studio (§6.3).

    E o lado de volta do fallback de rotulagem: sai daqui, rotula la, e volta
    pela importacao.
    """
    projeto = _do_usuario(sessao, projeto_id, usuario)
    por_classe = {c.id: c.class_id for c in projeto.classes}
    ordenadas = sorted(projeto.classes, key=lambda c: c.class_id)

    imagens = list(sessao.scalars(select(Imagem).where(Imagem.projeto_id == projeto.id)).all())

    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as pacote:
        pacote.writestr("classes.txt", "".join(f"{c.nome}\n" for c in ordenadas))
        pacote.writestr(
            "notes.json",
            '{\n  "categories": [\n'
            + ",\n".join(f'    {{"id": {c.class_id}, "name": "{c.nome}"}}' for c in ordenadas)
            + '\n  ],\n  "info": {"contributor": "VisaoComp"}\n}\n',
        )
        for imagem in imagens:
            arquivo = absoluto(imagem.arquivo)
            if not arquivo.is_file():
                continue
            base = f"{imagem.sha256[:16]}"
            pacote.write(arquivo, f"images/{base}.jpg")
            pacote.writestr(
                f"labels/{base}.txt",
                escrever_caixas(
                    [Caixa(por_classe[a.classe_id], a.xc, a.yc, a.w, a.h) for a in imagem.anotacoes]
                ),
            )

    buffer.seek(0)
    return StreamingResponse(
        buffer,
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{projeto.slug}-yolo.zip"'},
    )
