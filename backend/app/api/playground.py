"""Playground: testar uma imagem solta contra o modelo ativo (§6.6, ADR-006).

Roda no processo web, com cache de UM modelo apenas. Isso e deliberado: a GPU
tem 6 GB e o treino precisa deles. Se houver treino executando, a predicao cai
para CPU em vez de disputar VRAM - lenta, mas nao derruba o treino.

A primeira inferencia CUDA num processo leva 5-20 s no Windows; por isso o
warm-up com uma imagem em branco ao carregar o modelo.
"""

from __future__ import annotations

import threading
import time
from io import BytesIO

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.projetos import _do_usuario
from app.core.rbac import usuario_atual
from app.db import obter_sessao
from app.models.modelo import Modelo
from app.models.treino import StatusTreino, Treino
from app.models.usuario import Usuario
from app.schemas.playground import DeteccaoSaida, PredicaoSaida
from app.services import modelos as servico
from app.services.imagens import EXTENSOES_ACEITAS, ImagemInvalida

MAX_BYTES = 20 * 1024 * 1024

roteador = APIRouter(prefix="/projetos/{projeto_id}/playground", tags=["playground"])

_trava = threading.Lock()
_cache: dict[str, object] = {"chave": None, "modelo": None}


def _carregar(caminho: str, device: str):
    """Cache de UM modelo. Trocar de modelo descarrega o anterior."""
    from ultralytics import YOLO

    chave = f"{caminho}|{device}"
    with _trava:
        if _cache["chave"] != chave:
            import numpy as np

            modelo = YOLO(caminho)
            # Warm-up: sem ele a primeira predicao real levaria 5-20 s e o
            # usuario acharia que travou.
            modelo.predict(np.zeros((640, 640, 3), dtype="uint8"), device=device, verbose=False)
            _cache["chave"] = chave
            _cache["modelo"] = modelo
        return _cache["modelo"]


def descarregar_cache() -> None:
    """Chamado pelo scheduler antes de entregar a GPU a um treino."""
    with _trava:
        _cache["chave"] = None
        _cache["modelo"] = None


@roteador.post("", response_model=PredicaoSaida)
async def predizer(
    projeto_id: int,
    arquivo: UploadFile = File(description="Imagem para testar"),
    conf: float = 0.25,
    sessao: Session = Depends(obter_sessao),
    usuario: Usuario = Depends(usuario_atual),
) -> PredicaoSaida:
    projeto = _do_usuario(sessao, projeto_id, usuario)
    if projeto.modelo_ativo_id is None:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Nenhum modelo ativo neste projeto. Promova e ative um modelo em 'Modelos'.",
        )
    modelo_bd = sessao.get(Modelo, projeto.modelo_ativo_id)
    if modelo_bd is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "Modelo ativo nao encontrado")

    dados = await arquivo.read(MAX_BYTES + 1)
    if len(dados) > MAX_BYTES:
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, "Imagem acima de 20 MB")
    nome = (arquivo.filename or "").lower()
    if not any(nome.endswith(e) for e in EXTENSOES_ACEITAS):
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            f"Extensao nao aceita. Use: {', '.join(sorted(EXTENSOES_ACEITAS))}",
        )

    # Treino em curso fica com a GPU; o playground aceita ser lento.
    treinando = sessao.scalars(
        select(Treino).where(Treino.status == StatusTreino.executando).limit(1)
    ).first()
    device = "cpu" if treinando else _device_disponivel()

    try:
        from PIL import Image

        with Image.open(BytesIO(dados)) as bruta:
            bruta.load()
            imagem = bruta.convert("RGB")
    except Exception as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Nao e uma imagem legivel") from exc

    inicio = time.perf_counter()
    try:
        rede = _carregar(str(servico.caminho_pesos(modelo_bd)), device)
        resultado = rede.predict(imagem, conf=conf, device=device, verbose=False)[0]
    except (ImagemInvalida, RuntimeError, OSError) as exc:
        raise HTTPException(
            status.HTTP_500_INTERNAL_SERVER_ERROR, f"Falha na predicao: {exc}"
        ) from exc
    ms = (time.perf_counter() - inicio) * 1000

    nomes = rede.names or {}
    defeituosas = {c.nome for c in projeto.classes if c.eh_defeito}
    deteccoes = []
    for caixa in resultado.boxes:
        indice = int(caixa.cls.item())
        nome_classe = str(nomes.get(indice, indice))
        x1, y1, x2, y2 = (float(v) for v in caixa.xyxy[0].tolist())
        deteccoes.append(
            DeteccaoSaida(
                classe=nome_classe,
                # `eh_defeito` vem do cadastro do projeto, nunca do nome do
                # modelo: e a mesma regra do veredito na inspecao (§7, inv. 5).
                eh_defeito=nome_classe in defeituosas,
                conf=float(caixa.conf.item()),
                x1=x1,
                y1=y1,
                x2=x2,
                y2=y2,
            )
        )

    return PredicaoSaida(
        modelo=modelo_bd.nome,
        modelo_versao=modelo_bd.versao,
        device=device,
        conf=conf,
        largura=imagem.width,
        altura=imagem.height,
        tempo_ms=round(ms, 1),
        deteccoes=sorted(deteccoes, key=lambda d: -d.conf),
    )


def _device_disponivel() -> str:
    try:
        import torch

        return "0" if torch.cuda.is_available() else "cpu"
    except ImportError:
        return "cpu"
