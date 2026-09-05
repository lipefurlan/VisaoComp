"""Estado do ambiente - o card 'Ambiente' do §3.1 (Train / `!nvidia-smi`)."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from app.core.gpu import ler_ambiente
from app.core.rbac import usuario_atual
from app.models.usuario import Usuario
from app.schemas.sistema import AmbienteSaida

roteador = APIRouter(prefix="/sistema", tags=["sistema"])


@roteador.get("/ambiente", response_model=AmbienteSaida)
def ambiente(_: Usuario = Depends(usuario_atual)) -> AmbienteSaida:
    return AmbienteSaida(**ler_ambiente().dict())


@roteador.get("/saude", tags=["sistema"])
def saude() -> dict[str, str]:
    """Sem auth: usado pelo `run_demo.ps1` para esperar a API subir."""
    return {"status": "ok"}
