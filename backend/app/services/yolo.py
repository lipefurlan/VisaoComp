"""Leitura e escrita do formato YOLO (§6.2, §6.3).

Uma caixa YOLO e `<class_id> <xc> <yc> <w> <h>`, tudo normalizado em [0,1] e
relativo ao centro. O arquivo e a interface com o Ultralytics, com o Label Studio
e com o pacote de implantacao - entao a validacao aqui e deliberadamente estrita:
um `.txt` silenciosamente errado vira rotulo trocado no treino, e isso so aparece
como "o modelo ficou ruim" tres fases depois.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

CASAS = 6
# Nome do Label Studio: `<8hex>-<nome original>`.
PREFIXO_LABEL_STUDIO = re.compile(r"^[0-9a-f]{8}-")
# `20250826_185120` ou `20250826_185120345` (iOS acrescenta milissegundos).
CARIMBO_NO_NOME = re.compile(r"(\d{8})[_-](\d{6})(\d{0,3})")


@dataclass(frozen=True)
class Caixa:
    class_id: int
    xc: float
    yc: float
    w: float
    h: float


class RotuloInvalido(Exception):
    pass


def nome_original(nome_arquivo: str) -> str:
    """Remove o prefixo hex que o Label Studio poe no nome exportado."""
    return PREFIXO_LABEL_STUDIO.sub("", nome_arquivo)


def carimbo_do_nome(nome_arquivo: str) -> datetime | None:
    """Extrai `capturado_em` do nome quando o EXIF nao existe."""
    achado = CARIMBO_NO_NOME.search(nome_arquivo)
    if not achado:
        return None
    data, hora, milis = achado.groups()
    try:
        base = datetime.strptime(f"{data}{hora}", "%Y%m%d%H%M%S")
    except ValueError:
        return None
    return base.replace(microsecond=int(milis.ljust(3, "0")) * 1000) if milis else base


def ler_caixas(texto: str, *, nc: int) -> list[Caixa]:
    """Converte o conteudo de um `.txt` em caixas.

    Levanta `RotuloInvalido` na primeira linha ruim, com o numero da linha: quem
    importa 108 arquivos precisa saber QUAL falhou, nao que "algo falhou".
    Arquivo vazio e valido e significa negativo explicito (`sem_objetos`).
    """
    caixas: list[Caixa] = []
    for numero, linha in enumerate(texto.splitlines(), start=1):
        linha = linha.strip()
        if not linha:
            continue

        partes = linha.split()
        if len(partes) != 5:
            raise RotuloInvalido(f"linha {numero}: esperava 5 campos, veio {len(partes)}")

        try:
            class_id = int(partes[0])
            xc, yc, w, h = (float(p) for p in partes[1:])
        except ValueError as exc:
            raise RotuloInvalido(f"linha {numero}: campo nao numerico") from exc

        if not 0 <= class_id < nc:
            raise RotuloInvalido(f"linha {numero}: class_id {class_id} fora de [0,{nc - 1}]")
        if not all(0.0 <= v <= 1.0 for v in (xc, yc, w, h)):
            raise RotuloInvalido(f"linha {numero}: coordenada fora de [0,1]")
        if w <= 0 or h <= 0:
            raise RotuloInvalido(f"linha {numero}: largura e altura precisam ser > 0")

        caixas.append(Caixa(class_id, xc, yc, w, h))
    return caixas


def escrever_caixas(caixas: list[Caixa]) -> str:
    """Formato identico ao do Label Studio: 6 casas, sem notacao cientifica."""
    return "".join(
        f"{c.class_id} {c.xc:.{CASAS}f} {c.yc:.{CASAS}f} {c.w:.{CASAS}f} {c.h:.{CASAS}f}\n"
        for c in caixas
    )


def px_para_normalizado(
    x1: float, y1: float, x2: float, y2: float, *, largura: int, altura: int
) -> tuple[float, float, float, float]:
    """Cantos em pixels -> centro/tamanho normalizados, recortado em [0,1]."""
    if largura <= 0 or altura <= 0:
        raise ValueError("dimensoes da imagem precisam ser positivas")
    x1, x2 = sorted((x1, x2))
    y1, y2 = sorted((y1, y2))
    x1, x2 = max(0.0, x1), min(float(largura), x2)
    y1, y2 = max(0.0, y1), min(float(altura), y2)
    return (
        round((x1 + x2) / 2 / largura, CASAS),
        round((y1 + y2) / 2 / altura, CASAS),
        round((x2 - x1) / largura, CASAS),
        round((y2 - y1) / altura, CASAS),
    )


def normalizado_para_px(
    xc: float, yc: float, w: float, h: float, *, largura: int, altura: int
) -> tuple[float, float, float, float]:
    """Inverso de `px_para_normalizado`: devolve os cantos em pixels."""
    meia_l, meia_a = w * largura / 2, h * altura / 2
    cx, cy = xc * largura, yc * altura
    return (cx - meia_l, cy - meia_a, cx + meia_l, cy + meia_a)


def ler_classes_txt(caminho: Path) -> list[str]:
    """Uma classe por linha, na ordem = `class_id`."""
    linhas = caminho.read_text(encoding="utf-8").splitlines()
    return [linha.strip() for linha in linhas if linha.strip()]
