"""Orquestra uma sessao de inspecao e grava seus eventos (§6.8, §11).

Aqui mora a fronteira: `app/inference/` nao conhece banco nem HTTP, e este
modulo e o unico que fala as duas linguas. O worker poe tuplas numa fila; o
`EventWriter` consome e grava. Manter essa fronteira e o que permitira extrair a
inspecao para o processo `visao-station` depois - o §11 pede isso explicitamente.
"""

from __future__ import annotations

import logging
import queue
import threading
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.storage import absoluto, pasta_projeto
from app.db import SessionLocal
from app.inference.camera_worker import CameraWorker, ConfigInspecao, Fonte, FrameHub
from app.inference.regras import Lampada, MotorDeRegras, OutputDispatcher, Regra, Webhook
from app.models.inspecao import (
    Camera,
    Evento,
    LogSaida,
    SessaoInspecao,
    StatusInspecao,
    TipoCamera,
)
from app.models.modelo import Modelo
from app.models.projeto import Projeto

log = logging.getLogger("inspecao")

LOTE_EVENTOS = 50
INTERVALO_GRAVACAO_S = 0.5

# Camera de quem acessa pelo navegador. Os quadros chegam por HTTP, entao o FPS
# real e o que a rede aguenta; 10 e so a estimativa inicial do tracker.
FONTE_NAVEGADOR = Fonte(tipo="navegador", endereco="navegador", fps_alvo=10)


class InspecaoInvalida(Exception):
    pass


class Sessao:
    """Uma inspecao viva: worker, hub, lampada e o gravador de eventos."""

    def __init__(self, sessao_id: int, worker: CameraWorker, hub: FrameHub, lampada: Lampada):
        self.id = sessao_id
        self.worker = worker
        self.hub = hub
        self.lampada = lampada
        self.encerrada = threading.Event()


class GerenciadorDeInspecoes:
    """Uma inspecao por vez: a GPU tem 6 GB e o treino tambem quer (§19)."""

    def __init__(self) -> None:
        self._sessoes: dict[int, Sessao] = {}
        self._trava = threading.Lock()

    # ---- consulta ------------------------------------------------------

    def ativa(self) -> Sessao | None:
        with self._trava:
            return next(iter(self._sessoes.values()), None)

    def obter(self, sessao_id: int) -> Sessao | None:
        with self._trava:
            return self._sessoes.get(sessao_id)

    # ---- ciclo ---------------------------------------------------------

    def iniciar(
        self,
        bd: Session,
        projeto: Projeto,
        camera: Camera | None,
        empresa_slug: str,
        *,
        modo: str = "linha",
        operador_id: int | None = None,
        modelo_id: int | None = None,
        device: str | None = None,
    ) -> SessaoInspecao:
        if self.ativa() is not None:
            raise InspecaoInvalida(
                "Ja existe uma inspecao em andamento. Encerre-a antes de comecar outra."
            )

        modelo = self._resolver_modelo(bd, projeto, modo, modelo_id)
        # `camera=None` = a camera do navegador de quem iniciou. Ela nao tem
        # cadastro: muda a cada pessoa e a cada computador.
        fonte = FONTE_NAVEGADOR if camera is None else self._resolver_fonte(camera, empresa_slug)
        linha_id = camera.linha_id if camera else None

        registro = SessaoInspecao(
            empresa_id=projeto.empresa_id,
            projeto_id=projeto.id,
            modelo_id=modelo.id,
            camera_id=camera.id if camera else None,
            linha_id=linha_id,
            operador_id=operador_id,
            modo=modo,
            conf_operacao=projeto.conf_padrao,
            conf_tracker=projeto.conf_tracker,
            frames_confirmacao=projeto.frames_confirmacao,
            t_confirmacao_ms=projeto.t_confirmacao_ms,
            fracao_nc_min=projeto.fracao_nc_min,
            dispositivo=device or "0",
            iniciada_em=datetime.now(UTC),
            status=StatusInspecao.ativa,
        )
        bd.add(registro)
        bd.commit()

        pasta = pasta_projeto(empresa_slug, projeto.slug) / "inspecoes" / str(registro.id)
        hub = FrameHub()
        lampada = Lampada()
        fila: queue.Queue = queue.Queue()

        worker = CameraWorker(
            fonte=fonte,
            config=ConfigInspecao(
                caminho_modelo=str(absoluto(modelo.arquivo)),
                classes_por_nome={c.nome: (c.id, c.eh_defeito) for c in projeto.classes},
                device=registro.dispositivo,
                conf_operacao=registro.conf_operacao,
                conf_tracker=registro.conf_tracker,
                frames_confirmacao=registro.frames_confirmacao,
                t_confirmacao_ms=registro.t_confirmacao_ms,
                fracao_nc_min=registro.fracao_nc_min,
                t_esquece_ms=projeto.t_esquece_ms,
                linha_id=linha_id,
                pasta_evidencias=pasta,
            ),
            motor=MotorDeRegras(self._carregar_regras(bd, projeto.id)),
            despachante=OutputDispatcher(
                {"lampada": lampada, "webhook": Webhook(self._segredo_webhook())}
            ),
            saida=fila,
            hub=hub,
        )

        sessao = Sessao(registro.id, worker, hub, lampada)
        with self._trava:
            self._sessoes[registro.id] = sessao

        threading.Thread(
            target=self._gravar_eventos,
            args=(registro.id, fila, sessao),
            name=f"event-writer-{registro.id}",
            daemon=True,
        ).start()
        worker.start()
        log.info("inspecao %s iniciada (%s)", registro.id, fonte.tipo)
        return registro

    def pausar(self, sessao_id: int, bd: Session) -> None:
        sessao = self._exigir(sessao_id)
        sessao.worker.pausar()
        self._marcar(bd, sessao_id, StatusInspecao.pausada)

    def retomar(self, sessao_id: int, bd: Session) -> None:
        sessao = self._exigir(sessao_id)
        sessao.worker.retomar()
        self._marcar(bd, sessao_id, StatusInspecao.ativa)

    def encerrar(self, sessao_id: int, bd: Session) -> None:
        sessao = self._exigir(sessao_id)
        sessao.worker.encerrar()
        # Espera o worker fechar as pecas pendentes e mandar o "fim" pela fila.
        sessao.encerrada.wait(timeout=10)
        with self._trava:
            self._sessoes.pop(sessao_id, None)
        self._marcar(bd, sessao_id, StatusInspecao.encerrada, finalizar=True)

    def receber_quadro(self, sessao_id: int, jpeg: bytes) -> None:
        """Quadro vindo do navegador: decodifica e entrega ao worker."""
        sessao = self._exigir(sessao_id)
        if sessao.worker.fonte.tipo != FONTE_NAVEGADOR.tipo:
            raise InspecaoInvalida("Esta inspecao le a camera do servidor, nao do navegador")

        import cv2
        import numpy as np

        frame = cv2.imdecode(np.frombuffer(jpeg, dtype=np.uint8), cv2.IMREAD_COLOR)
        if frame is None:
            raise InspecaoInvalida("Quadro invalido: nao e um JPEG legivel")
        sessao.worker.grabber.empurrar(frame)

    def _exigir(self, sessao_id: int) -> Sessao:
        sessao = self.obter(sessao_id)
        if sessao is None:
            raise InspecaoInvalida("Inspecao nao esta em andamento")
        return sessao

    # ---- gravacao ------------------------------------------------------

    def _gravar_eventos(self, sessao_id: int, fila: queue.Queue, sessao: Sessao) -> None:
        """EventWriter: consome a fila e grava em lotes.

        Roda em thread propria porque o worker nao pode esperar disco. Grava por
        UUID gerado no worker, entao reprocessar a mesma fila e idempotente.
        """
        pendentes: list[tuple] = []
        while True:
            try:
                tipo, dados = fila.get(timeout=INTERVALO_GRAVACAO_S)
            except queue.Empty:
                if pendentes:
                    self._descarregar(sessao_id, pendentes, sessao)
                    pendentes = []
                continue

            if tipo == "fim":
                if pendentes:
                    self._descarregar(sessao_id, pendentes, sessao)
                self._finalizar_estatisticas(sessao_id, sessao, dados)
                sessao.encerrada.set()
                return

            pendentes.append(dados)
            if len(pendentes) >= LOTE_EVENTOS:
                self._descarregar(sessao_id, pendentes, sessao)
                pendentes = []

    def _descarregar(self, sessao_id: int, pendentes: list[dict], sessao: Sessao) -> None:
        try:
            with SessionLocal() as bd:
                registro = bd.get(SessaoInspecao, sessao_id)
                if registro is None:
                    return
                for item in pendentes:
                    self._gravar_um(bd, registro, item, sessao)
                bd.commit()
        except Exception:
            # Perder telemetria e ruim; derrubar a inspecao e pior.
            log.exception("gravar eventos da inspecao %s", sessao_id)

    def _gravar_um(self, bd: Session, registro: SessaoInspecao, item: dict, sessao: Sessao) -> None:
        peca = item["peca"]
        if bd.get(Evento, item["uuid"]) is not None:
            return  # idempotente: o UUID vem do worker

        # O despacho acontece AQUI, na thread do gravador, e nao no laco de
        # inferencia: o webhook faz I/O de rede e travaria a captura.
        despachos = sessao.worker.despachante.despachar(item.get("sinais") or [], peca)
        for despacho in despachos:
            sessao.worker.latencias.registrar(
                despacho.latencia_decisao_ms, despacho.latencia_frame_ms
            )

        primeiro = despachos[0] if despachos else None
        agora = datetime.now(UTC)

        evento = Evento(
            uuid=item["uuid"],
            sessao_id=registro.id,
            track_id=peca.track_id,
            classe_final_id=peca.classe_final_id,
            classe_nome=peca.classe_final,
            nao_conforme=peca.nao_conforme,
            veredito=peca.veredito.value,
            conf_max_nc=peca.conf_max_nc,
            conf_max_geral=peca.conf_max_geral,
            conf_media=peca.conf_media,
            fracao_nc=peca.fracao_nc,
            frames=peca.frames,
            bbox_json=list(peca.bbox),
            crop=item.get("crop"),
            primeiro_ts=peca.primeiro_ts,
            t_captura=peca.t_captura_confirmacao,
            t_decisao=item.get("t_decisao"),
            t_sinal=primeiro.resultado.t_sinal if primeiro else None,
            latencia_frame_ms=primeiro.latencia_frame_ms if primeiro else None,
            latencia_decisao_ms=primeiro.latencia_decisao_ms if primeiro else None,
            ts=agora,
            turno=registro.turno,
            sinal_enviado=bool(primeiro and primeiro.resultado.sucesso),
        )
        bd.add(evento)
        # Flush ANTES dos logs: `logs_saida.evento_uuid` referencia esta linha, e
        # sem isso o SQLAlchemy inseria o log primeiro (nao ha relationship que
        # lhe ensine a ordem). A FK falhava e o LOTE INTEIRO fazia rollback -
        # eventos sumiam do banco com os sinais ja disparados, e a sessao
        # terminava dizendo "8 sinais, 1 nao conformidade".
        bd.flush()

        for despacho in despachos:
            bd.add(
                LogSaida(
                    regra_id=despacho.sinal.regra.id,
                    evento_uuid=item["uuid"],
                    ts=agora,
                    t_sinal=despacho.resultado.t_sinal,
                    latencia_ms=despacho.latencia_decisao_ms,
                    sucesso=despacho.resultado.sucesso,
                    ack=despacho.resultado.ack,
                    resposta=despacho.resultado.resposta,
                    tentativas=despacho.resultado.tentativas,
                )
            )

        registro.total_pecas += 1
        if peca.nao_conforme:
            registro.total_nc += 1
        elif peca.veredito.value == "indeterminada":
            registro.total_indeterminadas += 1
        if peca.classe_final:
            contagem = dict(registro.por_classe_json)
            contagem[peca.classe_final] = contagem.get(peca.classe_final, 0) + 1
            registro.por_classe_json = contagem

    def _finalizar_estatisticas(self, sessao_id: int, sessao: Sessao, dados: dict) -> None:
        try:
            with SessionLocal() as bd:
                registro = bd.get(SessaoInspecao, sessao_id)
                if registro is None:
                    return
                stats = dados.get("stats")
                if stats:
                    registro.fps_medio = stats.fps
                    registro.fps_min = stats.fps_min
                medidas = sessao.worker.latencias.p50_p95()
                registro.latencia_decisao_p50_ms = medidas["decisao_p50"]
                registro.latencia_decisao_p95_ms = medidas["decisao_p95"]
                registro.latencia_frame_p50_ms = medidas["frame_p50"]
                registro.sinais_emitidos = sessao.worker.despachante.emitidos
                registro.sinais_falhos = sessao.worker.despachante.falhos
                if dados.get("erro"):
                    registro.status = StatusInspecao.erro
                bd.commit()
        except Exception:
            log.exception("finalizar estatisticas da inspecao %s", sessao_id)

    def _marcar(
        self, bd: Session, sessao_id: int, status: StatusInspecao, *, finalizar: bool = False
    ) -> None:
        registro = bd.get(SessaoInspecao, sessao_id)
        if registro is None:
            return
        registro.status = status
        if finalizar:
            registro.encerrada_em = datetime.now(UTC)
        bd.commit()

    # ---- resolucao -----------------------------------------------------

    def _resolver_modelo(
        self, bd: Session, projeto: Projeto, modo: str, modelo_id: int | None
    ) -> Modelo:
        """Em `modo=linha` o modelo e SEMPRE o ativo do projeto (§4).

        Deixar o operador escolher o modelo na linha permitiria inspecionar com
        um peso experimental sem ninguem perceber.
        """
        alvo = modelo_id if (modo == "teste" and modelo_id) else projeto.modelo_ativo_id
        if alvo is None:
            raise InspecaoInvalida(
                "Nenhum modelo ativo neste projeto. Promova e ative um modelo antes."
            )
        modelo = bd.get(Modelo, alvo)
        if modelo is None or modelo.projeto_id != projeto.id:
            raise InspecaoInvalida("Modelo nao encontrado neste projeto")
        return modelo

    def _resolver_fonte(self, camera: Camera, empresa_slug: str) -> Fonte:
        if camera.tipo is TipoCamera.arquivo:
            # §16: video de fonte `arquivo` so pode vir de storage/<empresa>/videos/.
            base = (absoluto(empresa_slug) / "videos").resolve()
            alvo = (base / camera.fonte).resolve()
            try:
                alvo.relative_to(base)
            except ValueError as exc:
                raise InspecaoInvalida("Caminho de video fora da pasta autorizada") from exc
            if not alvo.is_file():
                raise InspecaoInvalida(f"Video nao encontrado: {camera.fonte}")
            endereco: str | int = str(alvo)
        elif camera.tipo is TipoCamera.usb:
            endereco = int(camera.fonte)
        else:
            endereco = camera.fonte

        return Fonte(
            tipo=camera.tipo.value,
            endereco=endereco,
            largura=camera.largura,
            altura=camera.altura,
            fps_alvo=camera.fps_alvo,
            loop=camera.loop,
        )

    @staticmethod
    def _carregar_regras(bd: Session, projeto_id: int) -> list[Regra]:
        from app.models.inspecao import RegraSaida

        registros = bd.scalars(
            select(RegraSaida).where(
                RegraSaida.projeto_id == projeto_id, RegraSaida.ativo.is_(True)
            )
        ).all()
        return [
            Regra(
                id=r.id,
                nome=r.nome,
                tipo=r.tipo.value,
                classes=tuple(r.classes_json or ()),
                conf_min=r.conf_min,
                frames_min=r.frames_min,
                cooldown_ms=r.cooldown_ms,
                atraso_ms=r.atraso_ms,
                pulso_ms=r.pulso_ms,
                params=dict(r.params_json or {}),
                linha_id=r.linha_id,
            )
            for r in registros
        ]

    @staticmethod
    def _segredo_webhook() -> str:
        from app.config import obter_config

        return obter_config().WEBHOOK_SECRET


def pasta_evidencias(empresa_slug: str, projeto_slug: str, sessao_id: int) -> Path:
    return pasta_projeto(empresa_slug, projeto_slug) / "inspecoes" / str(sessao_id)


gerenciador = GerenciadorDeInspecoes()
