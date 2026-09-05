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
from app.core.storage import absoluto, raiz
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
    alvo = absoluto(caminho).resolve()

    # Path traversal: `..` no caminho nao pode sair do storage.
    try:
        alvo.relative_to(raiz().resolve())
    except ValueError as exc:
        raise RECUSADO from exc

    # O caminho no storage e `<empresa>/<projeto>/...`, entao ele proprio diz a
    # quem o arquivo pertence - e o ticket precisa ser daquele projeto.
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

    if not alvo.is_file():
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Arquivo nao encontrado")

    # Privado: o ticket expira, mas o arquivo nao pode ficar em cache compartilhado.
    return FileResponse(alvo, headers={"Cache-Control": "private, max-age=900"})
