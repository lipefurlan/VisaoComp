"""Entrega de arquivos do `storage/` para `<img>` e downloads (§8, §16).

A credencial aqui e o ticket curto, nunca o access token: `<img>` nao manda
cabecalho, e um token de 8 h na URL acabaria no historico e nos logs.
"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query, status
from fastapi.responses import FileResponse

from app.core import tickets
from app.core.storage import absoluto, raiz

roteador = APIRouter(prefix="/arquivos", tags=["arquivos"])


@roteador.get("/{caminho:path}")
def servir(caminho: str, t: str = Query(description="Ticket do escopo do projeto")) -> FileResponse:
    alvo = absoluto(caminho).resolve()

    # Path traversal: `..` no caminho nao pode sair do storage.
    try:
        alvo.relative_to(raiz().resolve())
    except ValueError as exc:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Caminho invalido") from exc

    # O escopo do ticket e o projeto, e o caminho no storage e
    # `<empresa>/<projeto>/...` - entao o proprio caminho diz a quem pertence.
    partes = caminho.split("/")
    if len(partes) < 3:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Caminho invalido")

    from app.db import SessionLocal
    from app.models.empresa import Empresa
    from app.models.projeto import Projeto

    with SessionLocal() as sessao:
        projeto = sessao.execute(
            Projeto.__table__.select()
            .join(Empresa.__table__, Empresa.id == Projeto.empresa_id)
            .where(Empresa.slug == partes[0], Projeto.slug == partes[1])
        ).first()

    if projeto is None or not tickets.verificar(t, f"projeto:{projeto.id}"):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Ticket invalido ou expirado")
    if not alvo.is_file():
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Arquivo nao encontrado")

    return FileResponse(alvo, headers={"Cache-Control": "private, max-age=900"})
