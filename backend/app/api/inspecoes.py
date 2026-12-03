"""Inspecao ao vivo: sessao, stream MJPEG e HUD (§6.8, §8, §11)."""

from __future__ import annotations

import asyncio
import json
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.projetos import _do_usuario
from app.core import tickets
from app.core.rbac import exigir_perfis, usuario_atual
from app.db import obter_sessao
from app.models.inspecao import Camera, Evento, LogSaida, SessaoInspecao
from app.models.inspecao import RegraSaida as RegraSaidaModel
from app.models.usuario import Perfil, Usuario
from app.schemas.inspecoes import (
    CameraEntrada,
    CameraSaida,
    EventoSaida,
    InspecaoEntrada,
    InspecaoSaida,
    RegraEntrada,
)
from app.schemas.inspecoes import RegraSaida as RegraSaida_
from app.services.inspecao import InspecaoInvalida, gerenciador

roteador = APIRouter(tags=["inspecao"])

# 3 clientes por inspecao (§16): cada um consome CPU codificando e banda.
MAX_CLIENTES_MJPEG = 3
_clientes: dict[int, int] = {}
# Um quadro de 640 px em JPEG 0,8 tem ~40 KB; 2 MB e folga, nao convite.
MAX_BYTES_QUADRO = 2 * 1024 * 1024


# ---- cameras -----------------------------------------------------------


@roteador.post(
    "/projetos/{projeto_id}/cameras",
    response_model=CameraSaida,
    status_code=status.HTTP_201_CREATED,
)
def criar_camera(
    projeto_id: int,
    dados: CameraEntrada,
    sessao: Session = Depends(obter_sessao),
    usuario: Usuario = Depends(exigir_perfis("admin", "supervisor")),
) -> Camera:
    _do_usuario(sessao, projeto_id, usuario)
    camera = Camera(
        empresa_id=usuario.empresa_id,
        linha_id=dados.linha_id,
        nome=dados.nome,
        tipo=dados.tipo,
        fonte=dados.fonte,
        largura=dados.largura,
        altura=dados.altura,
        fps_alvo=dados.fps_alvo,
        loop=dados.loop,
    )
    sessao.add(camera)
    sessao.commit()
    return camera


@roteador.get("/cameras", response_model=list[CameraSaida])
def listar_cameras(
    sessao: Session = Depends(obter_sessao), usuario: Usuario = Depends(usuario_atual)
) -> list[Camera]:
    return list(
        sessao.scalars(
            select(Camera).where(Camera.empresa_id == usuario.empresa_id).order_by(Camera.id)
        ).all()
    )


@roteador.post("/cameras/{camera_id}/testar", response_model=CameraSaida)
def testar_camera(
    camera_id: int,
    sessao: Session = Depends(obter_sessao),
    usuario: Usuario = Depends(exigir_perfis("admin", "supervisor")),
) -> Camera:
    """Abre a fonte e le um frame. O `run_demo.ps1` exige teste recente (§13).

    Descobrir que a webcam nao abre na frente da banca e o pior momento possivel.
    """
    camera = sessao.get(Camera, camera_id)
    if camera is None or camera.empresa_id != usuario.empresa_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Camera nao encontrada")

    from app.inference.camera_worker import Grabber

    ok = False
    try:
        grabber = Grabber(gerenciador._resolver_fonte(camera, usuario.empresa.slug))
        captura = grabber.abrir()
        if captura and captura.isOpened():
            lido, _frame = captura.read()
            ok = bool(lido)
        if captura:
            captura.release()
    except (InspecaoInvalida, Exception):
        ok = False

    camera.testada_em = datetime.now(UTC)
    camera.ultimo_teste_ok = ok
    sessao.commit()
    return camera


# ---- sessao ------------------------------------------------------------


@roteador.post(
    "/projetos/{projeto_id}/inspecoes",
    response_model=InspecaoSaida,
    status_code=status.HTTP_201_CREATED,
)
def iniciar(
    projeto_id: int,
    dados: InspecaoEntrada,
    sessao: Session = Depends(obter_sessao),
    usuario: Usuario = Depends(usuario_atual),
) -> SessaoInspecao:
    projeto = _do_usuario(sessao, projeto_id, usuario)
    camera: Camera | None = None
    if not dados.navegador:
        camera = sessao.get(Camera, dados.camera_id) if dados.camera_id else None
        if camera is None or camera.empresa_id != usuario.empresa_id:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Camera nao encontrada")

    # §4: o operador so inspeciona em `modo=linha` com o modelo ativo. Escolher
    # modelo na linha permitiria rodar um peso experimental sem ninguem ver.
    modo = dados.modo
    modelo_id = dados.modelo_id
    if usuario.perfil is Perfil.operador:
        modo, modelo_id = "linha", None

    try:
        return gerenciador.iniciar(
            sessao,
            projeto,
            camera,
            usuario.empresa.slug,
            modo=modo,
            operador_id=usuario.id,
            modelo_id=modelo_id,
            device=dados.device,
        )
    except InspecaoInvalida as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc


@roteador.get("/inspecoes/ativa", response_model=InspecaoSaida | None)
def ativa(
    sessao: Session = Depends(obter_sessao), usuario: Usuario = Depends(usuario_atual)
) -> SessaoInspecao | None:
    """Rota estatica declarada ANTES de `/inspecoes/{id}` (§8)."""
    viva = gerenciador.ativa()
    if viva is None:
        return None
    registro = sessao.get(SessaoInspecao, viva.id)
    return registro if registro and registro.empresa_id == usuario.empresa_id else None


def _minha(sessao: Session, inspecao_id: int, usuario: Usuario) -> SessaoInspecao:
    registro = sessao.get(SessaoInspecao, inspecao_id)
    if registro is None or registro.empresa_id != usuario.empresa_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Inspecao nao encontrada")
    return registro


@roteador.get("/inspecoes/{inspecao_id}", response_model=InspecaoSaida)
def detalhar(
    inspecao_id: int,
    sessao: Session = Depends(obter_sessao),
    usuario: Usuario = Depends(usuario_atual),
) -> SessaoInspecao:
    return _minha(sessao, inspecao_id, usuario)


@roteador.post("/inspecoes/{inspecao_id}/quadro", status_code=status.HTTP_204_NO_CONTENT)
async def quadro(
    inspecao_id: int,
    request: Request,
    sessao: Session = Depends(obter_sessao),
    usuario: Usuario = Depends(usuario_atual),
) -> Response:
    """Um quadro JPEG da camera do navegador (inspecao com `navegador=true`).

    Declarada ANTES de `/inspecoes/{id}/{acao}`, senao aquela rota a engoliria.
    Corpo cru (`image/jpeg`), sem multipart: e um quadro a cada ~100 ms pelo
    tunel, e o envelope do multipart so somaria bytes.
    """
    _minha(sessao, inspecao_id, usuario)
    corpo = await request.body()
    if not corpo:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Quadro vazio")
    if len(corpo) > MAX_BYTES_QUADRO:
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, "Quadro grande demais")
    try:
        # Decodificar JPEG e CPU: fora do event loop.
        await run_in_threadpool(gerenciador.receber_quadro, inspecao_id, corpo)
    except InspecaoInvalida as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@roteador.post("/inspecoes/{inspecao_id}/{acao}", response_model=InspecaoSaida)
def controlar(
    inspecao_id: int,
    acao: str,
    sessao: Session = Depends(obter_sessao),
    usuario: Usuario = Depends(usuario_atual),
) -> SessaoInspecao:
    registro = _minha(sessao, inspecao_id, usuario)
    metodos = {
        "pausar": gerenciador.pausar,
        "retomar": gerenciador.retomar,
        "encerrar": gerenciador.encerrar,
    }
    if acao not in metodos:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"Acao '{acao}' nao existe")
    try:
        metodos[acao](inspecao_id, sessao)
    except InspecaoInvalida as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc
    sessao.refresh(registro)
    return registro


@roteador.get("/inspecoes/{inspecao_id}/eventos", response_model=list[EventoSaida])
def eventos(
    inspecao_id: int,
    limite: int = Query(default=50, ge=1, le=500),
    sessao: Session = Depends(obter_sessao),
    usuario: Usuario = Depends(usuario_atual),
) -> list[Evento]:
    registro = _minha(sessao, inspecao_id, usuario)
    return list(
        sessao.scalars(
            select(Evento)
            .where(Evento.sessao_id == registro.id)
            .order_by(Evento.ts.desc())
            .limit(limite)
        ).all()
    )


# ---- stream ------------------------------------------------------------


@roteador.get("/inspecoes/{inspecao_id}/ticket")
def emitir_ticket(
    inspecao_id: int,
    sessao: Session = Depends(obter_sessao),
    usuario: Usuario = Depends(usuario_atual),
) -> dict:
    """Ticket curto para o `<img>` do MJPEG. O access token nunca vai na URL (§8)."""
    _minha(sessao, inspecao_id, usuario)
    return {"ticket": tickets.emitir(f"inspecao:{inspecao_id}", segundos=60)}


@roteador.get("/inspecoes/{inspecao_id}/stream.mjpeg")
def stream(inspecao_id: int, t: str = Query(description="Ticket da inspecao")) -> StreamingResponse:
    if not tickets.verificar(t, f"inspecao:{inspecao_id}"):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Ticket invalido ou expirado")

    sessao = gerenciador.obter(inspecao_id)
    if sessao is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "Inspecao nao esta em andamento")

    if _clientes.get(inspecao_id, 0) >= MAX_CLIENTES_MJPEG:
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            f"Limite de {MAX_CLIENTES_MJPEG} visualizacoes simultaneas atingido",
        )

    def gerar():
        _clientes[inspecao_id] = _clientes.get(inspecao_id, 0) + 1
        versao = 0
        try:
            while True:
                pacote = sessao.hub.esperar(versao)
                if pacote is None:
                    return
                jpeg, _dados, versao = pacote
                if jpeg is None:
                    continue
                yield b"--quadro\r\nContent-Type: image/jpeg\r\n\r\n" + jpeg + b"\r\n"
        finally:
            _clientes[inspecao_id] = max(0, _clientes.get(inspecao_id, 1) - 1)

    return StreamingResponse(gerar(), media_type="multipart/x-mixed-replace; boundary=quadro")


@roteador.get("/inspecoes/{inspecao_id}/hud")
async def hud(
    inspecao_id: int, t: str = Query(description="Ticket da inspecao")
) -> StreamingResponse:
    """HUD por SSE: contagem, FPS, latencias e a lampada.

    SSE e nao WebSocket porque o fluxo e de mao unica e reconecta sozinho -
    metade do codigo para o mesmo resultado.

    Autentica por TICKET, nao por Bearer: `EventSource` nao permite cabecalho
    personalizado. E o mesmo ticket do MJPEG, com o mesmo escopo e a mesma
    validade curta.
    """
    if not tickets.verificar(t, f"inspecao:{inspecao_id}"):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Ticket invalido ou expirado")

    async def eventos_hud():
        while True:
            sessao = gerenciador.obter(inspecao_id)
            if sessao is None:
                yield f"data: {json.dumps({'ativa': False})}\n\n"
                return
            estado = {
                "ativa": True,
                **sessao.hub.estado(),
                "lampada": sessao.lampada.snapshot(),
            }
            yield f"data: {json.dumps(estado)}\n\n"
            # 15 msg/s seria mais do que o olho aproveita; 4 basta para o HUD.
            await asyncio.sleep(0.25)

    return StreamingResponse(eventos_hud(), media_type="text/event-stream")


# ---- regras de saida ---------------------------------------------------


@roteador.post(
    "/projetos/{projeto_id}/regras",
    response_model=RegraSaida_,
    status_code=status.HTTP_201_CREATED,
)
def criar_regra(
    projeto_id: int,
    dados: RegraEntrada,
    sessao: Session = Depends(obter_sessao),
    usuario: Usuario = Depends(exigir_perfis("admin", "supervisor")),
) -> RegraSaidaModel:
    """Regra no-code: "quando NC de tal classe, faca tal coisa" (§3.2).

    O segredo do webhook NAO entra em `params_json` - ele vai para o banco e para
    a tela. O segredo vem do `.env` na hora de assinar (§16).
    """
    _do_usuario(sessao, projeto_id, usuario)
    regra = RegraSaidaModel(
        projeto_id=projeto_id,
        linha_id=dados.linha_id,
        nome=dados.nome,
        classes_json=dados.classes,
        conf_min=dados.conf_min,
        frames_min=dados.frames_min,
        cooldown_ms=dados.cooldown_ms,
        atraso_ms=dados.atraso_ms,
        pulso_ms=dados.pulso_ms,
        tipo=dados.tipo,
        params_json=dados.params,
    )
    sessao.add(regra)
    sessao.commit()
    return regra


@roteador.get("/projetos/{projeto_id}/regras", response_model=list[RegraSaida_])
def listar_regras(
    projeto_id: int,
    sessao: Session = Depends(obter_sessao),
    usuario: Usuario = Depends(usuario_atual),
) -> list[RegraSaidaModel]:
    _do_usuario(sessao, projeto_id, usuario)
    return list(
        sessao.scalars(
            select(RegraSaidaModel)
            .where(RegraSaidaModel.projeto_id == projeto_id)
            .order_by(RegraSaidaModel.id)
        ).all()
    )


@roteador.post("/regras/{regra_id}/testar")
def testar_regra(
    regra_id: int,
    sessao: Session = Depends(obter_sessao),
    usuario: Usuario = Depends(exigir_perfis("admin", "supervisor")),
) -> dict:
    """Dispara a regra com um evento falso. Sem isto, so se descobre que o
    webhook esta errado quando a primeira peca ruim passa - na banca."""
    regra = sessao.get(RegraSaidaModel, regra_id)
    if regra is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Regra nao encontrada")
    projeto = _do_usuario(sessao, regra.projeto_id, usuario)

    from app.config import obter_config
    from app.inference.regras import Lampada, Regra, Webhook

    convertida = Regra(
        id=regra.id,
        nome=regra.nome,
        tipo=regra.tipo.value,
        classes=tuple(regra.classes_json or ()),
        conf_min=regra.conf_min,
        frames_min=regra.frames_min,
        cooldown_ms=0,
        atraso_ms=0,
        pulso_ms=regra.pulso_ms,
        params=dict(regra.params_json or {}),
        linha_id=regra.linha_id,
    )
    adaptadores = {
        "lampada": Lampada(),
        "webhook": Webhook(obter_config().WEBHOOK_SECRET),
    }
    adaptador = adaptadores.get(convertida.tipo)
    if adaptador is None:
        raise HTTPException(
            status.HTTP_501_NOT_IMPLEMENTED, f"Tipo '{convertida.tipo}' ainda nao implementado"
        )

    resultado = adaptador.executar(
        {"evento_id": "teste", "classe": "TESTE", "conf": 1.0, "projeto": projeto.slug},
        convertida,
    )
    sessao.add(
        LogSaida(
            regra_id=regra.id,
            ts=datetime.now(UTC),
            t_sinal=resultado.t_sinal,
            sucesso=resultado.sucesso,
            ack=resultado.ack,
            resposta=resultado.resposta,
            tentativas=resultado.tentativas,
            teste=True,
        )
    )
    sessao.commit()
    return {
        "sucesso": resultado.sucesso,
        "resposta": resultado.resposta,
        "tentativas": resultado.tentativas,
    }
