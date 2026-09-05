"""Ingestao de imagem: EXIF, original, versao de trabalho, thumb e sha256 (§6.2).

A versao de trabalho tem 1600 px no maior lado e e a que a UI serve e o treino
padrao consome. O original so e guardado quando `config_json.guardar_original`
esta ligado (padrao para upload/import) - ele existe para o `imgsz=1280` de
defeitos pequenos e para rotular no Label Studio, os dois casos do plano em que
o downscale custaria informacao.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from datetime import UTC, datetime
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageOps, UnidentifiedImageError

from app.services.yolo import carimbo_do_nome, nome_original

LADO_TRABALHO = 1600
LADO_THUMB = 320
QUALIDADE_TRABALHO = 92
QUALIDADE_THUMB = 80
EXTENSOES_ACEITAS = {".jpg", ".jpeg", ".png", ".bmp"}


class ImagemInvalida(Exception):
    pass


@dataclass
class ImagemProcessada:
    sha256: str
    nome_original: str
    largura: int
    altura: int
    capturado_em: datetime | None
    caminho_trabalho: Path
    caminho_thumb: Path
    caminho_original: Path | None


def sha256_de(dados: bytes) -> str:
    return hashlib.sha256(dados).hexdigest()


def _capturado_em(imagem: Image.Image, nome: str) -> datetime | None:
    """EXIF DateTimeOriginal; se nao houver, o carimbo do nome; se nao, None.

    Nunca `now()`: uma data inventada aqui viraria um bloco de sessao falso no
    import, e o split por sessao confia nisso.
    """
    try:
        exif = imagem.getexif()
        # 36867 = DateTimeOriginal, 306 = DateTime
        for etiqueta in (36867, 306):
            bruto = exif.get(etiqueta)
            if bruto:
                return datetime.strptime(str(bruto), "%Y:%m:%d %H:%M:%S").replace(tzinfo=UTC)
    except (AttributeError, ValueError, OSError):
        pass
    achado = carimbo_do_nome(nome)
    return achado.replace(tzinfo=UTC) if achado else None


def processar(
    dados: bytes,
    nome_arquivo: str,
    *,
    pasta_projeto: Path,
    guardar_original: bool = True,
) -> ImagemProcessada:
    """Grava as tres versoes em disco e devolve os metadados para o banco.

    O sha256 e do conteudo ORIGINAL recebido, nao da versao de trabalho: e ele que
    detecta a mesma foto reenviada, e reprocessar muda bytes de saida.
    """
    if not dados:
        raise ImagemInvalida("arquivo vazio")

    sha = sha256_de(dados)
    limpo = nome_original(nome_arquivo)

    try:
        with Image.open(BytesIO(dados)) as bruta:
            bruta.load()
            # Reabrir pelo Pillow ja descarta EXIF malicioso (§16); o transpose
            # aplica a rotacao ANTES de descartar a orientacao.
            endireitada = ImageOps.exif_transpose(bruta)
            quando = _capturado_em(bruta, limpo)
    except (UnidentifiedImageError, OSError) as exc:
        raise ImagemInvalida(f"nao e uma imagem legivel: {exc}") from exc

    with endireitada:
        trabalho = endireitada.convert("RGB")
        trabalho.thumbnail((LADO_TRABALHO, LADO_TRABALHO), Image.Resampling.LANCZOS)
        largura, altura = trabalho.size

        caminho_trabalho = pasta_projeto / "images" / f"{sha}.jpg"
        caminho_trabalho.parent.mkdir(parents=True, exist_ok=True)
        trabalho.save(caminho_trabalho, "JPEG", quality=QUALIDADE_TRABALHO, optimize=True)

        miniatura = trabalho.copy()
        miniatura.thumbnail((LADO_THUMB, LADO_THUMB), Image.Resampling.LANCZOS)
        caminho_thumb = pasta_projeto / "thumbs" / f"{sha}.jpg"
        caminho_thumb.parent.mkdir(parents=True, exist_ok=True)
        miniatura.save(caminho_thumb, "JPEG", quality=QUALIDADE_THUMB, optimize=True)

    caminho_original = None
    if guardar_original:
        caminho_original = pasta_projeto / "originals" / f"{sha}{Path(limpo).suffix.lower()}"
        caminho_original.parent.mkdir(parents=True, exist_ok=True)
        caminho_original.write_bytes(dados)

    return ImagemProcessada(
        sha256=sha,
        nome_original=limpo,
        largura=largura,
        altura=altura,
        capturado_em=quando,
        caminho_trabalho=caminho_trabalho,
        caminho_thumb=caminho_thumb,
        caminho_original=caminho_original,
    )
