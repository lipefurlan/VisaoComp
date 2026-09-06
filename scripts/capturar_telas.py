"""Captura as telas reais da plataforma para a vitrine.

O app guarda o token em `localStorage` sob a origem `127.0.0.1:8000`, e
`localStorage` e por origem - uma pagina `file://` nao consegue escrever la.
A saida e semear pela PROPRIA origem: a rota do SPA serve qualquer arquivo real
de `frontend/dist`, entao gravamos um `semente.html` temporario ali, abrimos ele
com um perfil de Chrome persistente, e as capturas seguintes ja entram logadas.

O `semente.html` e apagado no fim, sempre.
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path

CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
BASE = "http://127.0.0.1:8000"
DIST = Path(r"C:\projetos\VisaoComp\frontend\dist")
SAIDA = Path(r"C:\projetos\VisaoComp\site\telas")

TELAS = [
    ("inspecao", "/inspecao", 1440, 1450),
    ("dashboard", "/dashboard", 1440, 1250),
    ("rotular", "/rotular", 1440, 1100),
    ("treinos", "/treinos", 1440, 1250),
    ("modelos", "/modelos", 1440, 1150),
    ("configuracoes", "/configuracoes", 1440, 1100),
]


def chrome(perfil: Path, url: str, largura: int, altura: int, destino: Path | None) -> None:
    cmd = [
        CHROME,
        "--headless=new",
        "--disable-gpu",
        "--hide-scrollbars",
        f"--user-data-dir={perfil}",
        f"--window-size={largura},{altura}",
        "--virtual-time-budget=8000",
    ]
    if destino:
        cmd.append(f"--screenshot={destino}")
    cmd.append(url)
    subprocess.run(cmd, capture_output=True, timeout=180)


def main() -> None:
    token = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))["token"]
    SAIDA.mkdir(parents=True, exist_ok=True)
    perfil = Path(tempfile.mkdtemp(prefix="chrome-telas-"))
    semente = DIST / "semente.html"

    semente.write_text(
        "<!doctype html><meta charset=utf-8><title>semeando</title><script>"
        'localStorage.setItem("visaocomp.auth", JSON.stringify('
        f'{{state:{{token:"{token}"}},version:0}}));'
        "document.title='pronto';</script>ok",
        encoding="utf-8",
    )
    try:
        # 1. semeia o token na origem certa
        chrome(perfil, f"{BASE}/semente.html", 800, 600, None)
        time.sleep(1)

        # 2. captura cada tela com o mesmo perfil, ja autenticado
        for nome, rota, largura, altura in TELAS:
            destino = SAIDA / f"{nome}.png"
            chrome(perfil, f"{BASE}{rota}", largura, altura, destino)
            tamanho = destino.stat().st_size if destino.exists() else 0
            print(f"  {nome:<15} {tamanho:>8} bytes")
            time.sleep(0.3)
    finally:
        semente.unlink(missing_ok=True)
        print("semente removida")


if __name__ == "__main__":
    main()
