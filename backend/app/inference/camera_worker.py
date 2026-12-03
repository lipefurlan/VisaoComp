"""Captura e inferencia ao vivo em threads (§11).

Duas threads por inspecao, e a divisao importa:

- `Grabber` le a fonte sem parar e guarda SO O ULTIMO frame. Se ele guardasse
  uma fila, a inspecao acumularia atraso: a peca ja teria passado quando o frame
  fosse processado, e a latencia medida seria uma ficcao. Descartar frame e o
  comportamento correto aqui - o que importa e o agora.
- `CameraWorker` pega o ultimo frame, roda `model.track`, alimenta o
  `PieceTracker` e despacha os sinais.

Nao importa FastAPI nem SQLAlchemy. Recebe callbacks e uma fila; quem grava no
banco e o EventWriter, do outro lado. E o que permite extrair este pacote para o
processo `visao-station` depois.
"""

from __future__ import annotations

import logging
import queue
import threading
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path

from app.inference.piece_tracker import Config, Deteccao, PieceTracker
from app.inference.regras import Latencias, MotorDeRegras, OutputDispatcher

log = logging.getLogger("inspecao")

ESPERA_FRAME_S = 1.0
QUALIDADE_JPEG = 75
# ByteTrack recebe conf baixa de proposito (§11): deteccoes fracas ajudam a
# manter o track vivo entre frames. Quem filtra por confianca e o veredito.
CONF_TRACKER_PADRAO = 0.10


@dataclass
class Fonte:
    """De onde vem o video. `arquivo` respeita o FPS nominal para nao correr."""

    tipo: str
    endereco: str | int
    largura: int = 1280
    altura: int = 720
    fps_alvo: int = 30
    loop: bool = False


class Grabber(threading.Thread):
    def __init__(self, fonte: Fonte) -> None:
        super().__init__(name="grabber", daemon=True)
        self.fonte = fonte
        self._parar = threading.Event()
        self._trava = threading.Lock()
        self._ultimo: tuple | None = None
        self._contador = 0
        self.falhas = 0
        self.terminou = False
        self._cap = None

    def abrir(self):
        import cv2

        if self.fonte.tipo == "usb":
            # CAP_DSHOW: no Windows o backend padrao demora ~3 s para abrir a
            # webcam e as vezes falha na segunda abertura.
            cap = cv2.VideoCapture(int(self.fonte.endereco), cv2.CAP_DSHOW)
            cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.fonte.largura)
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.fonte.altura)
        else:
            cap = cv2.VideoCapture(str(self.fonte.endereco))
        return cap

    def empurrar(self, frame) -> None:
        """Fonte `navegador`: o quadro chega pela API em vez de sair de uma camera.

        Mesma regra do resto: guarda so o ultimo. Se o navegador mandar mais
        rapido do que o modelo processa, os excedentes sao descartados aqui.
        """
        with self._trava:
            self._contador += 1
            self._ultimo = (frame, time.perf_counter(), self._contador)

    def run(self) -> None:
        if self.fonte.tipo == "navegador":
            # Nada a abrir: a camera esta no computador de quem acessa, e os
            # quadros chegam por `empurrar`. A thread so espera o fim.
            self._parar.wait()
            return

        self._cap = self.abrir()
        if not self._cap or not self._cap.isOpened():
            self.falhas += 1
            self.terminou = True
            log.error("nao consegui abrir a fonte %s", self.fonte.endereco)
            return

        intervalo = 1 / max(1, self.fonte.fps_alvo)
        while not self._parar.is_set():
            ok, frame = self._cap.read()
            if not ok:
                if self.fonte.tipo == "arquivo":
                    if self.fonte.loop:
                        import cv2

                        self._cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                        continue
                    self.terminou = True
                    break
                self.falhas += 1
                time.sleep(0.02)
                continue

            with self._trava:
                self._contador += 1
                self._ultimo = (frame, time.perf_counter(), self._contador)

            if self.fonte.tipo == "arquivo":
                # Sem isto o vídeo seria consumido na velocidade do disco e as
                # latências medidas não teriam relação com a linha real.
                time.sleep(intervalo)

        if self._cap:
            self._cap.release()

    def ultimo_novo(self, visto: int, timeout: float = ESPERA_FRAME_S):
        """Bloqueia ate haver um frame com contador maior que `visto`."""
        limite = time.perf_counter() + timeout
        while time.perf_counter() < limite:
            with self._trava:
                if self._ultimo and self._ultimo[2] > visto:
                    return self._ultimo
            if self.terminou:
                return None
            time.sleep(0.002)
        return None

    def parar(self) -> None:
        self._parar.set()


class FrameHub:
    """Ultimo JPEG anotado + ultimo estado, para MJPEG e WebSocket (§11)."""

    def __init__(self) -> None:
        self._condicao = threading.Condition()
        self._jpeg: bytes | None = None
        self._dados: dict = {}
        self._versao = 0
        self._fechado = False

    def publicar(self, jpeg: bytes, dados: dict) -> None:
        with self._condicao:
            self._jpeg = jpeg
            self._dados = dados
            self._versao += 1
            self._condicao.notify_all()

    def esperar(self, versao_vista: int, timeout: float = 2.0):
        with self._condicao:
            if self._versao <= versao_vista and not self._fechado:
                self._condicao.wait(timeout)
            if self._fechado:
                return None
            return self._jpeg, self._dados, self._versao

    def estado(self) -> dict:
        with self._condicao:
            return dict(self._dados)

    def fechar(self) -> None:
        with self._condicao:
            self._fechado = True
            self._condicao.notify_all()


@dataclass
class ConfigInspecao:
    caminho_modelo: str
    classes_por_nome: dict[str, tuple[int, bool]]
    device: str = "0"
    imgsz: int = 640
    conf_operacao: float = 0.50
    conf_tracker: float = CONF_TRACKER_PADRAO
    frames_confirmacao: int = 5
    t_confirmacao_ms: int = 200
    fracao_nc_min: float = 0.40
    t_esquece_ms: int = 1000
    linha_id: int | None = None
    pasta_evidencias: Path | None = None
    guardar_frame_cheio: bool = False


@dataclass
class Estatisticas:
    frames: int = 0
    fps: float = 0.0
    fps_min: float | None = None
    idade_frame_ms: float = 0.0
    janela: list[float] = field(default_factory=list)


class CameraWorker(threading.Thread):
    def __init__(
        self,
        fonte: Fonte,
        config: ConfigInspecao,
        motor: MotorDeRegras,
        despachante: OutputDispatcher,
        saida: queue.Queue,
        hub: FrameHub,
    ) -> None:
        super().__init__(name="camera-worker", daemon=True)
        self.fonte = fonte
        self.config = config
        self.motor = motor
        self.despachante = despachante
        self.saida = saida
        self.hub = hub

        self._parar = threading.Event()
        self._pausa = threading.Event()
        self.stats = Estatisticas()
        self.latencias = Latencias()
        self.tracker = PieceTracker(
            Config(
                conf_operacao=config.conf_operacao,
                frames_confirmacao=config.frames_confirmacao,
                t_confirmacao_ms=config.t_confirmacao_ms,
                fracao_nc_min=config.fracao_nc_min,
                t_esquece_ms=config.t_esquece_ms,
            ),
            fps_inicial=fonte.fps_alvo,
        )
        self.erro: str | None = None
        # Criado aqui, e nao no `run`, para a API conseguir empurrar quadros
        # quando a fonte e o navegador.
        self.grabber = Grabber(fonte)

    # ---- ciclo ---------------------------------------------------------

    def run(self) -> None:
        grabber = self.grabber
        grabber.start()
        try:
            modelo = self._carregar_modelo()
        except Exception as excecao:
            self.erro = f"nao consegui carregar o modelo: {excecao}"
            log.exception("carregar modelo")
            grabber.parar()
            self.hub.fechar()
            return

        visto = 0
        try:
            while not self._parar.is_set():
                if self._pausa.is_set():
                    time.sleep(0.05)
                    continue

                pacote = grabber.ultimo_novo(visto)
                if pacote is None:
                    if grabber.terminou:
                        break
                    continue

                frame, t_captura, visto = pacote
                self._processar(modelo, frame, t_captura)
        except Exception as excecao:
            self.erro = repr(excecao)
            log.exception("laco de inspecao")
        finally:
            self._encerrar(grabber)

    def _carregar_modelo(self):
        import numpy as np
        from ultralytics import YOLO

        modelo = YOLO(self.config.caminho_modelo)
        # Warm-up: a primeira inferencia CUDA num processo leva 5-20 s no Windows.
        # Sem isto a primeira peca da demo seria perdida.
        modelo.predict(
            np.zeros((self.config.imgsz, self.config.imgsz, 3), dtype="uint8"),
            device=self.config.device,
            verbose=False,
        )
        return modelo

    def _processar(self, modelo, frame, t_captura: float) -> None:
        import cv2

        inicio = time.perf_counter()
        self.stats.idade_frame_ms = (inicio - t_captura) * 1000

        resultado = modelo.track(
            frame,
            persist=True,
            conf=self.config.conf_tracker,
            iou=0.5,
            imgsz=self.config.imgsz,
            device=self.config.device,
            verbose=False,
        )[0]

        deteccoes = self._converter(resultado, modelo.names or {})
        fechadas = self.tracker.atualizar(deteccoes, t_captura)

        for peca in fechadas:
            self._fechar_peca(peca, frame)

        self._contabilizar(inicio)
        anotado = self._desenhar(cv2, frame, resultado, modelo.names or {})
        ok, buffer = cv2.imencode(".jpg", anotado, [cv2.IMWRITE_JPEG_QUALITY, QUALIDADE_JPEG])
        if ok:
            self.hub.publicar(buffer.tobytes(), self._estado())

    def _converter(self, resultado, nomes: dict) -> list[Deteccao]:
        caixas = getattr(resultado, "boxes", None)
        if caixas is None or caixas.id is None:
            # Sem ids o ByteTrack ainda nao associou nada; nao ha peca a contar.
            return []

        deteccoes = []
        for indice in range(len(caixas)):
            nome = str(nomes.get(int(caixas.cls[indice].item()), ""))
            classe_id, eh_defeito = self.config.classes_por_nome.get(nome, (None, False))
            x1, y1, x2, y2 = (float(v) for v in caixas.xyxy[indice].tolist())
            deteccoes.append(
                Deteccao(
                    track_id=int(caixas.id[indice].item()),
                    classe_id=classe_id if classe_id is not None else -1,
                    classe_nome=nome,
                    # `eh_defeito` sai do cadastro do projeto, nunca do nome que o
                    # modelo usa (§7, invariante 5).
                    eh_defeito=eh_defeito,
                    conf=float(caixas.conf[indice].item()),
                    bbox=(x1, y1, x2, y2),
                )
            )
        return deteccoes

    def _fechar_peca(self, peca, frame) -> None:
        peca_uuid = str(uuid.uuid4())
        peca.uuid = peca_uuid  # type: ignore[attr-defined]
        t_decisao = time.perf_counter()

        recorte = self._recortar(frame, peca.bbox) if peca.nao_conforme else None

        # Avalia as regras aqui - e computacao pura, microssegundos - mas NAO
        # despacha. O webhook faz I/O de rede com timeout de 3 s, e despachar
        # nesta thread trava a captura: medido, o FPS minimo caiu de 25,0 para
        # 10,8 e pecas deixaram de ser contadas porque os frames se perderam.
        # Quem despacha e a thread do EventWriter, que ja existe para I/O.
        sinais = self.motor.avaliar(peca, t_decisao, linha_id=self.config.linha_id)

        self.saida.put(
            (
                "evento",
                {
                    "uuid": peca_uuid,
                    "peca": peca,
                    "t_decisao": t_decisao,
                    "crop": recorte,
                    "sinais": sinais,
                },
            )
        )

    def _recortar(self, frame, bbox) -> str | None:
        """Evidencia da NC. Por padrao so o recorte, nao o frame inteiro (§16)."""
        pasta = self.config.pasta_evidencias
        if pasta is None:
            return None
        import cv2

        try:
            altura, largura = frame.shape[:2]
            x1, y1, x2, y2 = (int(v) for v in bbox)
            x1, y1 = max(0, x1), max(0, y1)
            x2, y2 = min(largura, x2), min(altura, y2)
            if x2 <= x1 or y2 <= y1:
                return None
            pasta.mkdir(parents=True, exist_ok=True)
            nome = f"{uuid.uuid4().hex[:16]}.jpg"
            cv2.imwrite(str(pasta / nome), frame[y1:y2, x1:x2])
            return nome
        except Exception:
            log.exception("recortar evidencia")
            return None

    def _desenhar(self, cv2, frame, resultado, nomes: dict):
        anotado = frame.copy()
        caixas = getattr(resultado, "boxes", None)
        if caixas is None:
            return anotado
        for indice in range(len(caixas)):
            conf = float(caixas.conf[indice].item())
            # Abaixo do limiar de operacao a caixa existe para o tracker, mas nao
            # para o olho: desenhar tudo poluiria a tela com ruido de conf 0,1.
            if conf < self.config.conf_operacao:
                continue
            nome = str(nomes.get(int(caixas.cls[indice].item()), ""))
            _, eh_defeito = self.config.classes_por_nome.get(nome, (None, False))
            x1, y1, x2, y2 = (int(v) for v in caixas.xyxy[indice].tolist())
            cor = (31, 38, 163) if eh_defeito else (170, 116, 40)  # BGR
            cv2.rectangle(anotado, (x1, y1), (x2, y2), cor, 2)
            cv2.putText(
                anotado,
                f"{nome} {conf:.2f}",
                (x1, max(14, y1 - 6)),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.5,
                cor,
                1,
                cv2.LINE_AA,
            )
        return anotado

    def _contabilizar(self, inicio: float) -> None:
        agora = time.perf_counter()
        self.stats.frames += 1
        self.stats.janela.append(agora)
        if len(self.stats.janela) > 30:
            del self.stats.janela[0]
        if len(self.stats.janela) > 1:
            intervalo = self.stats.janela[-1] - self.stats.janela[0]
            if intervalo > 0:
                self.stats.fps = round((len(self.stats.janela) - 1) / intervalo, 1)
                if self.stats.fps_min is None or self.stats.fps < self.stats.fps_min:
                    self.stats.fps_min = self.stats.fps
        _ = inicio

    def _estado(self) -> dict:
        return {
            **self.tracker.snapshot(),
            "fps": self.stats.fps,
            "idade_frame_ms": round(self.stats.idade_frame_ms, 1),
            "latencias": self.latencias.p50_p95(),
        }

    def _encerrar(self, grabber: Grabber) -> None:
        for peca in self.tracker.encerrar():
            peca.uuid = str(uuid.uuid4())  # type: ignore[attr-defined]
            agora = time.perf_counter()
            # As pecas que sobraram tambem passam pelas regras: uma NC vista no
            # ultimo frame do video e NC do mesmo jeito. Antes esta lista ia
            # vazia e o sinal dessas pecas nunca saia.
            self.saida.put(
                (
                    "evento",
                    {
                        "uuid": peca.uuid,
                        "peca": peca,
                        "t_decisao": agora,
                        "crop": None,
                        "sinais": self.motor.avaliar(peca, agora, linha_id=self.config.linha_id),
                    },
                )
            )
        grabber.parar()
        # Sinal de saida volta ao estado conhecido: encerrar nao pode deixar a
        # lampada travada em vermelho.
        self.despachante.estado_seguro("OK")
        self.saida.put(("fim", {"erro": self.erro, "stats": self.stats}))
        self.hub.fechar()

    # ---- controle ------------------------------------------------------

    def pausar(self) -> None:
        self._pausa.set()

    def retomar(self) -> None:
        self._pausa.clear()

    def encerrar(self) -> None:
        self._parar.set()
