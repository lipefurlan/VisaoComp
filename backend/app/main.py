"""Ponto de entrada. Um processo serve a API e o build do front (§5, §18)."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.api import (
    arquivos,
    auth,
    configuracoes,
    convites_acesso,
    dashboard,
    datasets,
    inspecoes,
    modelos,
    playground,
    ponte,
    projetos,
    rotulagem,
    sistema,
    treinos,
    upload,
)
from app.config import RAIZ_REPO, desligar_sync_ultralytics, obter_config
from app.services.training_scheduler import scheduler

DIST_FRONT = RAIZ_REPO / "frontend" / "dist"


@asynccontextmanager
async def ciclo_de_vida(_: FastAPI):
    obter_config()
    desligar_sync_ultralytics()
    scheduler.iniciar()
    try:
        yield
    finally:
        scheduler.encerrar()


app = FastAPI(
    title="VisaoComp",
    description="Plataforma de visao computacional para inspecao de qualidade",
    version="0.1.0",
    lifespan=ciclo_de_vida,
)

app.include_router(auth.roteador, prefix="/api")
app.include_router(sistema.roteador, prefix="/api")
app.include_router(projetos.roteador, prefix="/api")
app.include_router(datasets.roteador, prefix="/api")
app.include_router(treinos.roteador, prefix="/api")
app.include_router(rotulagem.roteador, prefix="/api")
app.include_router(modelos.roteador, prefix="/api")
app.include_router(playground.roteador, prefix="/api")
app.include_router(ponte.roteador, prefix="/api")
app.include_router(inspecoes.roteador, prefix="/api")
app.include_router(dashboard.roteador, prefix="/api")
app.include_router(arquivos.roteador, prefix="/api")
app.include_router(configuracoes.roteador, prefix="/api")
app.include_router(convites_acesso.roteador, prefix="/api")
app.include_router(upload.roteador, prefix="/api")

# O build do React e servido pelo mesmo processo: mesma origem, sem CORS (§18).
if DIST_FRONT.is_dir():
    app.mount("/assets", StaticFiles(directory=DIST_FRONT / "assets"), name="assets")

    @app.get("/{caminho:path}", include_in_schema=False)
    def spa(caminho: str) -> FileResponse:
        arquivo = DIST_FRONT / caminho
        if caminho and arquivo.is_file():
            return FileResponse(arquivo)
        return FileResponse(DIST_FRONT / "index.html")
