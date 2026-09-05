"""Leitura do ambiente de GPU (§14/F0, §19).

Orcamento de VRAM por `torch.cuda.mem_get_info()` antes de treinar, inspecionar ou sugerir
caixas. Tudo aqui degrada com elegancia: sem torch instalado a API continua subindo.
"""

from __future__ import annotations

import platform
import sys
from dataclasses import asdict, dataclass


@dataclass
class Ambiente:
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

    def dict(self) -> dict:
        return asdict(self)


def _plataforma() -> str:
    """`platform.release()` devolve "10" no Windows 11 - o build e quem separa os dois.

    Este texto vai para o relatorio de treino e para a monografia, entao dizer
    "Windows 10" numa maquina Windows 11 e um erro que se propaga.
    """
    sistema = platform.system()
    if sistema != "Windows":
        return f"{sistema} {platform.release()}"
    try:
        build = int(platform.version().split(".")[-1])
    except (ValueError, IndexError):
        return f"Windows {platform.release()}"
    return f"Windows {'11' if build >= 22000 else '10'} (build {build})"


def _versao(modulo: str) -> str | None:
    try:
        from importlib.metadata import version

        return version(modulo)
    except Exception:
        return None


def ler_ambiente() -> Ambiente:
    torch_versao = torch_cuda = gpu_nome = motivo = None
    cuda_disponivel = False
    vram_total = vram_livre = None

    try:
        import torch
    except ImportError:
        motivo = "torch nao instalado (rode o setup do backend - README, Dia 0)"
    else:
        torch_versao = torch.__version__
        torch_cuda = torch.version.cuda
        try:
            cuda_disponivel = torch.cuda.is_available()
        except Exception as exc:
            motivo = f"torch.cuda.is_available() falhou: {exc}"
        if cuda_disponivel:
            try:
                gpu_nome = torch.cuda.get_device_name(0)
                livre, total = torch.cuda.mem_get_info()
                vram_livre = round(livre / 1e9, 2)
                vram_total = round(total / 1e9, 2)
            except Exception as exc:
                motivo = f"leitura de VRAM falhou: {exc}"
        elif motivo is None:
            motivo = (
                "CUDA indisponivel: build CPU do torch ou driver antigo "
                "(o plano exige driver NVIDIA >= 560)"
            )

    return Ambiente(
        python=sys.version.split()[0],
        plataforma=_plataforma(),
        torch_versao=torch_versao,
        torch_cuda=torch_cuda,
        cuda_disponivel=cuda_disponivel,
        gpu_nome=gpu_nome,
        vram_total_gb=vram_total,
        vram_livre_gb=vram_livre,
        ultralytics_versao=_versao("ultralytics"),
        opencv_versao=_versao("opencv-python"),
        motivo_indisponivel=motivo,
    )


def vram_livre_gb() -> float | None:
    """Usado pelo scheduler e pela inspecao antes de alocar (§19)."""
    return ler_ambiente().vram_livre_gb
