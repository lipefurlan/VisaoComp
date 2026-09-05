"""Entrega de arquivos do `storage/` para `<img>` e downloads (§8, §16).

A credencial aqui e o ticket curto, nunca o access token: `<img>` nao manda
cabecalho, e um token de 8 h na URL acabaria no historico e nos logs.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import tickets
from app.core.storage import absoluto, pasta_projeto
from app.db import obter_sessao
from app.models.empresa import Empresa
from app.models.projeto import Projeto

roteador = APIRouter(prefix="/arquivos", tags=["arquivos"])

RECUSADO = HTTPException(status.HTTP_403_FORBIDDEN, "Ticket invalido ou expirado")


@roteador.get("/{caminho:path}")
def servir(
    caminho: str,
    t: str = Query(description="Ticket do escopo do projeto"),
    sessao: Session = Depends(obter_sessao),
) -> FileResponse:
    # O caminho no storage e `<empresa>/<projeto>/...`, entao o proprio prefixo
    # diz a quem o arquivo pertence - e o ticket precisa ser daquele projeto.
    partes = caminho.split("/")
    if len(partes) < 3:
        raise RECUSADO

    projeto_id = sessao.scalar(
        select(Projeto.id)
        .join(Empresa, Empresa.id == Projeto.empresa_id)
        .where(Empresa.slug == partes[0], Projeto.slug == partes[1])
    )
    if projeto_id is None or not tickets.verificar(t, f"projeto:{projeto_id}"):
        raise RECUSADO

    # O alvo RESOLVIDO tem de cair dentro da pasta DESTE projeto, nao apenas
    # dentro do storage.
    #
    # Conferir so contra a raiz do storage era um buraco de verdade: o prefixo
    # `demo/tubos/` continua valendo o ticket mesmo quando o resto do caminho
    # sobe de novo com `..`. Um ticket legitimo da galeria servia
    # `demo/tubos/../../app.db` - o banco inteiro, com os hashes de senha - e
    # `demo/tubos/../../outra-empresa/.../foto.jpg`, furando o isolamento entre
    # empresas. O caminho cru diz uma coisa e o caminho resolvido faz outra;
    # a autorizacao tem de olhar para o resolvido.
    alvo = absoluto(caminho).resolve()
    pasta_do_projeto = pasta_projeto(partes[0], partes[1]).resolve()
    try:
        alvo.relative_to(pasta_do_projeto)
    except ValueError as exc:
        raise RECUSADO from exc

    if not alvo.is_file():
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Arquivo nao encontrado")

    # Privado: o ticket expira, mas o arquivo nao pode ficar em cache compartilhado.
    return FileResponse(alvo, headers={"Cache-Control": "private, max-age=900"})
