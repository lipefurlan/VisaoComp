"""Configuracao central.

Precisa ser importado ANTES de qualquer `import ultralytics` (PLANO.md §5.1): define
`YOLO_CONFIG_DIR` e desliga o sync de telemetria do Ultralytics.
"""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

RAIZ_REPO = Path(__file__).resolve().parents[2]


class Config(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(RAIZ_REPO / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # >= 32 bytes (§16). O padrao serve apenas para testes; o .env real e obrigatorio.
    SECRET_KEY: str = "dev-inseguro-nao-use-em-producao-troque-no-env-com-64-hex"
    DATABASE_URL: str = f"sqlite+pysqlite:///{RAIZ_REPO}/storage/app.db"
    STORAGE_ROOT: Path = RAIZ_REPO / "storage"
    YOLO_CONFIG_DIR: Path = RAIZ_REPO / "storage" / ".ultralytics"

    # Licenca: base64 da chave publica Ed25519. Vazio = sem verificacao (so em dev).
    LICENSE_PUBLIC_KEY: str = ""
    LICENSE_CARENCIA_DIAS: int = 7

    WEBHOOK_SECRET: str = "troque"
    LABEL_STUDIO_URL: str = "http://localhost:8080"
    IMPORT_ROOTS: str = ""
    BACKUP_DIR: str = ""
    BIND_HOST: str = "127.0.0.1"
    ACCESS_TOKEN_HOURS: int = 8

    # Senhas dos usuarios demo criados pelo seed. O repositorio e publico, entao
    # nenhuma senha fica no codigo: vazio = o seed sorteia uma e imprime uma vez.
    SENHA_DEMO_ADMIN: str = ""
    SENHA_DEMO_SUPERVISOR: str = ""
    SENHA_DEMO_OPERADOR: str = ""

    # Pagina publica do projeto (a vitrine estatica). A tela do celular oferece
    # um caminho de volta para ca depois da demonstracao - sem isso o professor
    # fica preso numa tela sem saida, porque `/celular` nao tem menu.
    # Vazio = o link nao aparece.
    SITE_PUBLICO: str = ""

    @property
    def raizes_import(self) -> list[Path]:
        """Caminhos autorizados para `import` de pasta local (§16)."""
        return [Path(p.strip()) for p in self.IMPORT_ROOTS.split(";") if p.strip()]


@lru_cache
def obter_config() -> Config:
    cfg = Config()
    # Antes de qualquer import de ultralytics/torch: fixa a pasta de config e os pesos.
    os.environ.setdefault("YOLO_CONFIG_DIR", str(cfg.YOLO_CONFIG_DIR))
    cfg.YOLO_CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    cfg.STORAGE_ROOT.mkdir(parents=True, exist_ok=True)
    return cfg


def desligar_sync_ultralytics() -> None:
    """`settings.update(sync=False)` - chamado na lifespan, nunca na importacao."""
    try:
        from ultralytics import settings as ul_settings

        if ul_settings.get("sync") is not False:
            ul_settings.update(sync=False)
    except Exception:  # ultralytics ausente (CI leve) ou settings.json travado
        pass
