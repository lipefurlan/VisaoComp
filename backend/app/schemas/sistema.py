from __future__ import annotations

from pydantic import BaseModel


class AmbienteSaida(BaseModel):
    python: str
    plataforma: str
    torch_versao: str | None
    torch_cuda: str | None
    cuda_disponivel: bool
    gpu_nome: str | None
    vram_total_gb: float | None
    vram_livre_gb: float | None
    ultralytics_versao: str | None
    opencv_versao: str | None
    motivo_indisponivel: str | None
