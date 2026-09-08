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

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy import select
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from app.api.projetos import _do_usuario
from app.config import obter_config
from app.core import tickets
from app.core.rbac import esquema_bearer, exigir_perfis, usuario_atual
from app.db import obter_sessao
from app.models.modelo import Modelo
from app.models.projeto import Projeto
from app.models.treino import StatusTreino, Treino
from app.models.usuario import Usuario
from app.schemas.playground import (
    ClasseDoConvite,
    ContextoConvite,
    ConviteSaida,
    DeteccaoSaida,
    PredicaoSaida,
)
from app.services import modelos as servico
from app.services.imagens import EXTENSOES_ACEITAS, ImagemInvalida

MAX_BYTES = 20 * 1024 * 1024

# Convite da tela do celular (ADR-008). Vale para ESTE endpoint e mais nada:
# o escopo carrega o id do projeto, entao um convite de um projeto nao abre
# outro, e nao existe rota de listagem que o aceite.
ESCOPO_CONVITE = "celular"
SEGUNDOS_CONVITE_PADRAO = 30 * 60
SEGUNDOS_CONVITE_MAX = 4 * 60 * 60

# Predicoes simultaneas. Na banca sao varios celulares apontando ao mesmo tempo
# para 6 GB de VRAM; sem teto, a fila de inferencia come a memoria que a
# inspecao ao vivo precisa. Recusar rapido e melhor que degradar todo mundo.
PREDICOES_SIMULTANEAS = 2
ESPERA_VAGA_S = 2.0

roteador = APIRouter(prefix="/projetos/{projeto_id}/playground", tags=["playground"])

_trava = threading.Lock()
_cache: dict[str, object] = {"chave": None, "modelo": None}
_vagas = threading.BoundedSemaphore(PREDICOES_SIMULTANEAS)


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


def acesso(
    projeto_id: int,
    convite: str | None = Query(
        default=None, description="Convite curto da tela do celular, em vez do Bearer"
    ),
    credencial: HTTPAuthorizationCredentials | None = Depends(esquema_bearer),
    sessao: Session = Depends(obter_sessao),
) -> Projeto:
    """Projeto acessivel por login OU por convite.

    O convite existe para a banca: um professor aponta o celular e ve o modelo
    funcionando sem receber uma senha. Ele nao e um login reduzido - e uma
    autorizacao para um endpoint so, com validade em minutos.

    A ordem importa: o convite e conferido ANTES do Bearer para que um convite
    valido funcione mesmo num navegador que ainda tem um token velho guardado.
    """
    if convite:
        if not tickets.verificar(convite, f"{ESCOPO_CONVITE}:{projeto_id}"):
            raise HTTPException(
                status.HTTP_401_UNAUTHORIZED, "Convite invalido ou expirado. Peca um novo."
            )
        projeto = sessao.get(Projeto, projeto_id)
        if projeto is None:
            # Nao deveria acontecer: a assinatura ja prende o id. Se o projeto
            # foi apagado depois de emitido, o convite morre junto.
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Projeto nao encontrado")
        return projeto

    return _do_usuario(sessao, projeto_id, usuario_atual(credencial, sessao))


@roteador.post("/convite", response_model=ConviteSaida)
def emitir_convite(
    projeto_id: int,
    minutos: int = Query(default=30, ge=1, le=SEGUNDOS_CONVITE_MAX // 60),
    sessao: Session = Depends(obter_sessao),
    usuario: Usuario = Depends(exigir_perfis("admin", "supervisor")),
) -> ConviteSaida:
    """Emite o convite que vira QR code na tela (ADR-008).

    So admin e supervisor emitem: quem recebe o convite nao pode gerar outro,
    entao a validade nao se estende sozinha.
    """
    projeto = _do_usuario(sessao, projeto_id, usuario)
    segundos = min(minutos * 60, SEGUNDOS_CONVITE_MAX)
    ticket = tickets.emitir(f"{ESCOPO_CONVITE}:{projeto.id}", segundos=segundos)
    return ConviteSaida(
        projeto_id=projeto.id,
        ticket=ticket,
        expira_em_s=segundos,
        caminho=f"/celular?p={projeto.id}&c={ticket}",
    )


@roteador.get("/convite/contexto", response_model=ContextoConvite)
def contexto_do_convite(
    projeto: Projeto = Depends(acesso),
    sessao: Session = Depends(obter_sessao),
) -> ContextoConvite:
    """O que a tela do celular precisa para desenhar as caixas com as cores certas."""
    modelo = sessao.get(Modelo, projeto.modelo_ativo_id) if projeto.modelo_ativo_id else None
    return ContextoConvite(
        projeto_id=projeto.id,
        projeto_nome=projeto.nome,
        modelo=modelo.nome if modelo else None,
        modelo_versao=modelo.versao if modelo else None,
        classes=[
            ClasseDoConvite(nome=c.nome, cor=c.cor, eh_defeito=c.eh_defeito)
            for c in projeto.classes
        ],
        conf_padrao=projeto.conf_padrao,
        site_publico=obter_config().SITE_PUBLICO or None,
    )


@roteador.post("", response_model=PredicaoSaida)
async def predizer(
    arquivo: UploadFile = File(description="Imagem para testar"),
    conf: float = 0.25,
    projeto: Projeto = Depends(acesso),
    sessao: Session = Depends(obter_sessao),
) -> PredicaoSaida:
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

    # A inferencia sai do laco de eventos. Ela e bloqueante e, com um treino em
    # curso, roda em CPU e leva segundos - dentro de um `async def` isso
    # congelaria a API inteira (progresso do treino, MJPEG da inspecao) para
    # todo mundo enquanto um celular manda um quadro.
    caminho_pesos = str(servico.caminho_pesos(modelo_bd))
    try:
        cruas, ms = await run_in_threadpool(_inferir, caminho_pesos, device, imagem, conf)
    except SemVaga as exc:
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            "Muitas predicoes ao mesmo tempo. Tente de novo em instantes.",
        ) from exc
    except (ImagemInvalida, RuntimeError, OSError) as exc:
        raise HTTPException(
            status.HTTP_500_INTERNAL_SERVER_ERROR, f"Falha na predicao: {exc}"
        ) from exc

    defeituosas = {c.nome for c in projeto.classes if c.eh_defeito}
    deteccoes = [
        DeteccaoSaida(
            classe=nome_classe,
            # `eh_defeito` vem do cadastro do projeto, nunca do nome do
            # modelo: e a mesma regra do veredito na inspecao (§7, inv. 5).
            eh_defeito=nome_classe in defeituosas,
            conf=confianca,
            x1=x1,
            y1=y1,
            x2=x2,
            y2=y2,
        )
        for nome_classe, confianca, x1, y1, x2, y2 in cruas
    ]

    return PredicaoSaida(
        modelo=modelo_bd.nome,
        modelo_versao=modelo_bd.versao,
        device=device,
        conf=conf,
        largura=imagem.width,
        altura=imagem.height,
        tempo_ms=ms,
        deteccoes=sorted(deteccoes, key=lambda d: -d.conf),
    )


class SemVaga(RuntimeError):
    """Nao havia vaga de inferencia dentro do tempo de espera."""


def _inferir(caminho: str, device: str, imagem, conf: float):
    """Roda numa thread do pool. Devolve so tipos simples.

    As caixas sao convertidas para float AQUI dentro: devolver os tensores da
    Ultralytics faria a conversao acontecer no laco de eventos, que e
    exatamente o que esta funcao existe para evitar.
    """
    if not _vagas.acquire(timeout=ESPERA_VAGA_S):
        raise SemVaga
    try:
        inicio = time.perf_counter()
        rede = _carregar(caminho, device)
        resultado = rede.predict(imagem, conf=conf, device=device, verbose=False)[0]
        ms = (time.perf_counter() - inicio) * 1000
        nomes = rede.names or {}
        cruas = []
        for caixa in resultado.boxes:
            x1, y1, x2, y2 = (float(v) for v in caixa.xyxy[0].tolist())
            cruas.append(
                (
                    str(nomes.get(int(caixa.cls.item()), int(caixa.cls.item()))),
                    float(caixa.conf.item()),
                    x1,
                    y1,
                    x2,
                    y2,
                )
            )
        return cruas, round(ms, 1)
    finally:
        _vagas.release()


def _device_disponivel() -> str:
    try:
        import torch

        return "0" if torch.cuda.is_available() else "cpu"
    except ImportError:
        return "cpu"
