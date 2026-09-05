"""Layout de `storage/` (§5.1) e escrita segura de arquivos.

    storage/<empresa>/<projeto>/{originals,images,thumbs,labels,datasets,runs,models,inspecoes}
    storage/<empresa>/videos/
    storage/app.db

Caminhos gravados no banco sao SEMPRE relativos a STORAGE_ROOT, para a pasta
inteira poder ser movida ou restaurada de backup sem reescrever o banco.
"""

from __future__ import annotations

from pathlib import Path

from app.config import obter_config

SUBPASTAS = (
    "originals",
    "images",
    "thumbs",
    "labels",
    "datasets",
    "runs",
    "models",
    "inspecoes",
)


def raiz() -> Path:
    return obter_config().STORAGE_ROOT


def pasta_projeto(empresa_slug: str, projeto_slug: str) -> Path:
    return raiz() / empresa_slug / projeto_slug


def preparar_projeto(empresa_slug: str, projeto_slug: str) -> Path:
    destino = pasta_projeto(empresa_slug, projeto_slug)
    for sub in SUBPASTAS:
        (destino / sub).mkdir(parents=True, exist_ok=True)
    return destino


def relativo(caminho: Path) -> str:
    """Caminho relativo a STORAGE_ROOT, com barras normais (portavel)."""
    return caminho.resolve().relative_to(raiz().resolve()).as_posix()


def absoluto(caminho_relativo: str) -> Path:
    return raiz() / caminho_relativo


def dentro_das_raizes_de_import(caminho: Path) -> bool:
    """§16: `importar` de pasta local so aceita caminhos sob IMPORT_ROOTS."""
    alvo = caminho.resolve()
    for permitida in obter_config().raizes_import:
        try:
            alvo.relative_to(permitida.resolve())
            return True
        except (ValueError, OSError):
            continue
    return False
