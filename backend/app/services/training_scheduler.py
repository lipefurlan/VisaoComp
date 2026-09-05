"""Fila de treino: thread daemon que lanca subprocessos e importa telemetria (§10).

Por que thread e nao task async: o tick faz I/O de arquivo e SQLite. Num
`asyncio.Task` isso bloquearia o event loop, e o SSE do progresso, o WebSocket do
HUD e o MJPEG da inspecao travariam junto - justamente as telas que precisam
responder enquanto um treino roda.

Por que subprocesso e nao thread: o treino e CUDA. Num crash de kernel, o
processo inteiro morre; isolado, leva so ele. E `Popen.poll()` da um watchdog
honesto de graca.

O worker nunca abre o banco. Ele escreve arquivos; esta classe importa. E o
contrato que mantem a invariante do §7: so a API escreve no SQLite.
"""

from __future__ import annotations

import gc
import json
import logging
import os
import subprocess
import sys
import threading
from datetime import UTC, datetime
from pathlib import Path

import psutil
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.config import RAIZ_REPO, obter_config
from app.db import SessionLocal
from app.models.modelo import Job, StatusJob, TipoJob
from app.models.treino import StatusTreino, Treino, TreinoEpoca

log = logging.getLogger("scheduler")

TICK_S = 2.0
RAIZ_BACKEND = RAIZ_REPO / "backend"
PASTA_PESOS = RAIZ_BACKEND / "weights"

# `fitness` do trainer do Ultralytics: 0,1*mAP50 + 0,9*mAP50-95.
PESO_MAP50 = 0.1
PESO_MAP50_95 = 0.9


class TrainingScheduler:
    def __init__(self) -> None:
        self._parar = threading.Event()
        self._thread: threading.Thread | None = None
        self._processos: dict[int, subprocess.Popen] = {}
        # Offset ja consumido de cada epochs.jsonl, por treino.
        self._offsets: dict[int, int] = {}
        self._processos_job: dict[int, subprocess.Popen] = {}

    # ---- ciclo de vida -------------------------------------------------

    def iniciar(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._parar.clear()
        self._reconciliar_orfaos()
        self._thread = threading.Thread(target=self._laco, name="training-scheduler", daemon=True)
        self._thread.start()
        log.info("scheduler de treino iniciado")

    def _reconciliar_orfaos(self) -> None:
        """Treinos marcados `executando` cujo processo morreu junto com a API.

        Sem isto a fila trava para sempre: o tick recusa lancar enquanto houver
        um `executando`, e esse registro nunca mais muda sozinho porque o
        processo que o alimentava nao existe mais.
        """
        try:
            with SessionLocal() as sessao:
                for treino in self.orfaos(sessao):
                    treino.status = StatusTreino.falhou
                    treino.erro = (
                        "a API foi encerrada durante este treino; o processo nao "
                        "sobreviveu. O last.pt pode estar na pasta do run."
                    )
                    treino.finalizado_em = datetime.now(UTC)
                    log.warning("treino %s reconciliado como falhou (orfao)", treino.id)
                sessao.commit()
        except Exception:
            log.exception("reconciliar treinos orfaos")

    def encerrar(self) -> None:
        self._parar.set()
        if self._thread:
            self._thread.join(timeout=5)

    def _laco(self) -> None:
        while not self._parar.is_set():
            try:
                with SessionLocal() as sessao:
                    self._tick(sessao)
            except Exception:
                # Um tick ruim nao pode matar a thread: sem ela, nenhum treino anda.
                log.exception("tick do scheduler falhou")
            self._parar.wait(TICK_S)

    # ---- tick ----------------------------------------------------------

    def _tick(self, sessao: Session) -> None:
        executando = list(
            sessao.scalars(select(Treino).where(Treino.status == StatusTreino.executando)).all()
        )
        for treino in executando:
            self._acompanhar(sessao, treino)

        # Jobs curtos (avaliar, exportar) andam mesmo com treino ativo, mas em
        # CPU: disputar VRAM com um treino de 18 min e como perder os dois.
        self._tick_jobs(sessao, treino_ativo=bool(executando))

        if executando:
            return  # 1 treino por vez: a GPU tem 6 GB

        agora = datetime.now(UTC)
        proximo = sessao.scalars(
            select(Treino)
            .where(Treino.status == StatusTreino.na_fila)
            .order_by(Treino.agendar_para.is_(None).desc(), Treino.agendar_para, Treino.id)
        ).first()
        if proximo is None:
            return
        if proximo.agendar_para and proximo.agendar_para.replace(tzinfo=UTC) > agora:
            return
        self._lancar(sessao, proximo)

    # ---- lancamento ----------------------------------------------------

    def _lancar(self, sessao: Session, treino: Treino) -> None:
        # Reivindica a linha ANTES de qualquer trabalho, com UPDATE condicional.
        #
        # Entre o SELECT que escolheu este treino e o lancamento passam dezenas a
        # centenas de ms (mkdir, liberar GPU, params.json, Popen). Nesse intervalo
        # o handler HTTP de cancelamento pode escrever `cancelado` - e antes desta
        # reivindicacao o commit final aqui sobrescrevia aquilo, fazendo um treino
        # cancelado rodar ate o fim. Na ordem inversa, o `cancelado` chegava depois
        # e o worker ficava orfao: vivo, nunca mais acompanhado (o tick so olha
        # `executando`) e com a fila lancando o proximo por cima - dois processos
        # CUDA nos mesmos 6 GB.
        #
        # Com o UPDATE condicional so um dos dois vence, e o perdedor enxerga isso.
        reivindicou = sessao.execute(
            update(Treino)
            .where(Treino.id == treino.id, Treino.status == StatusTreino.na_fila)
            .values(status=StatusTreino.executando, iniciado_em=datetime.now(UTC))
        ).rowcount
        sessao.commit()
        if not reivindicou:
            log.info("treino %s ja nao estava na fila; nao lancado", treino.id)
            return
        sessao.refresh(treino)

        pasta = Path(treino.pasta)
        pasta.mkdir(parents=True, exist_ok=True)
        (pasta / "CANCEL").unlink(missing_ok=True)

        self._liberar_gpu()

        (pasta / "params.json").write_text(
            json.dumps(self._parametros(treino), ensure_ascii=False, indent=2), encoding="utf-8"
        )

        cfg = obter_config()
        ambiente = {
            **os.environ,
            "PYTHONUNBUFFERED": "1",
            "PYTHONPATH": str(RAIZ_BACKEND),
            "YOLO_CONFIG_DIR": str(cfg.YOLO_CONFIG_DIR),
            # Reduz fragmentacao de VRAM: importante nos 6 GB compartilhados (§19).
            "PYTORCH_CUDA_ALLOC_CONF": "expandable_segments:True",
        }
        flags = 0
        if sys.platform == "win32":
            flags = subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.CREATE_NO_WINDOW

        try:
            registro = open(pasta / "train.log", "a", encoding="utf-8", errors="replace")  # noqa: SIM115
            processo = subprocess.Popen(
                [sys.executable, "-m", "app.workers.train", "--pasta", str(pasta)],
                # cwd em weights/: o `check_amp` carrega 'yolo11n.pt' relativo ao
                # cwd, e assim ele acha o arquivo local em vez de baixar (offline).
                cwd=str(PASTA_PESOS),
                stdout=registro,
                stderr=subprocess.STDOUT,
                creationflags=flags,
                env=ambiente,
            )
        except OSError as excecao:
            treino.status = StatusTreino.falhou
            treino.erro = f"nao foi possivel lancar o worker: {excecao}"
            treino.finalizado_em = datetime.now(UTC)
            sessao.commit()
            return

        self._processos[treino.id] = processo
        self._offsets[treino.id] = 0
        treino.pid = processo.pid
        try:
            treino.pid_create_time = psutil.Process(processo.pid).create_time()
        except psutil.Error:
            treino.pid_create_time = None
        # `status` e `iniciado_em` ja foram gravados na reivindicacao acima.
        sessao.commit()
        log.info("treino %s lancado (pid %s)", treino.id, processo.pid)

    def _liberar_gpu(self) -> None:
        """Descarrega o cache de modelos da API antes de entregar a GPU ao treino."""
        try:
            from app.api.playground import descarregar_cache

            descarregar_cache()
        except Exception:
            log.exception("descarregar cache de modelos")
        gc.collect()
        try:
            import torch

            if torch.cuda.is_available():
                torch.cuda.empty_cache()
        except Exception:
            log.exception("empty_cache")

    def _parametros(self, treino: Treino) -> dict:
        """Tudo o que o worker precisa. Ele nao abre o banco (§10)."""
        dataset = treino.dataset
        return {
            "data_yaml": str(Path(obter_config().STORAGE_ROOT) / dataset.data_yaml)
            if dataset
            else None,
            "pesos_iniciais": treino.pesos_iniciais,
            "epochs": treino.epochs,
            "imgsz": treino.imgsz,
            "batch": treino.batch,
            "device": treino.device,
            "patience": treino.patience,
            "seed": treino.seed,
            **treino.params_json,
        }

    # ---- acompanhamento ------------------------------------------------

    def _acompanhar(self, sessao: Session, treino: Treino) -> None:
        pasta = Path(treino.pasta)
        self._importar_epocas(sessao, treino, pasta)
        self._importar_progresso(sessao, treino, pasta)

        concluido = pasta / "done.json"
        if concluido.exists():
            self._finalizar(sessao, treino, concluido)
            return

        if self._morreu(treino):
            treino.status = StatusTreino.falhou
            treino.erro = (
                "processo encerrado inesperadamente; veja train.log. O last.pt "
                "pode estar disponivel na pasta do run."
            )
            treino.finalizado_em = datetime.now(UTC)
            sessao.commit()
            log.warning("treino %s: processo sumiu", treino.id)

    def _morreu(self, treino: Treino) -> bool:
        processo = self._processos.get(treino.id)
        if processo is not None:
            return processo.poll() is not None

        # Depois de um restart da API nao temos mais o Popen. O PID sozinho nao
        # basta: o Windows reusa numero, e um processo novo herdando o PID
        # deixaria o treino "executando" para sempre.
        if treino.pid is None:
            return True
        try:
            processo_atual = psutil.Process(treino.pid)
        except psutil.NoSuchProcess:
            return True
        if treino.pid_create_time is None:
            return False
        return abs(processo_atual.create_time() - treino.pid_create_time) > 1.0

    def _importar_progresso(self, sessao: Session, treino: Treino, pasta: Path) -> None:
        arquivo = pasta / "progress.json"
        if not arquivo.exists():
            return
        # `read_bytes` deixa a janela de leitura minima; se o worker estiver
        # trocando o arquivo agora, tentamos de novo no proximo tick.
        try:
            dados = json.loads(arquivo.read_bytes())
        except (OSError, ValueError):
            return
        epoca = int(dados.get("epoca", 0))
        if epoca and epoca != treino.epoca_atual:
            treino.epoca_atual = epoca
            sessao.commit()

    def _importar_epocas(self, sessao: Session, treino: Treino, pasta: Path) -> None:
        arquivo = pasta / "epochs.jsonl"
        if not arquivo.exists():
            return
        try:
            conteudo = arquivo.read_text(encoding="utf-8")
        except OSError:
            return

        offset = self._offsets.get(treino.id, 0)
        novas = conteudo[offset:].splitlines()
        if not novas:
            return
        self._offsets[treino.id] = len(conteudo)

        ja_gravadas = {
            (e.epoca, e.final_eval)
            for e in sessao.scalars(
                select(TreinoEpoca).where(TreinoEpoca.treino_id == treino.id)
            ).all()
        }

        for linha in novas:
            linha = linha.strip()
            if not linha:
                continue
            try:
                dados = json.loads(linha)
            except ValueError:
                continue
            chave = (int(dados.get("epoca", 0)), bool(dados.get("final_eval")))
            if chave in ja_gravadas:
                continue
            ja_gravadas.add(chave)
            sessao.add(_epoca_de(treino.id, dados))
        sessao.commit()

    def _finalizar(self, sessao: Session, treino: Treino, arquivo: Path) -> None:
        try:
            dados = json.loads(arquivo.read_bytes())
        except (OSError, ValueError):
            return

        status = dados.get("status", "concluido")
        treino.status = {
            "concluido": StatusTreino.concluido,
            "cancelado": StatusTreino.cancelado,
            "falhou": StatusTreino.falhou,
        }.get(status, StatusTreino.falhou)
        treino.erro = dados.get("erro")
        treino.metricas_json = dados.get("metricas_best") or {}
        treino.versoes_json = dados.get("versoes") or {}
        treino.tempo_total_s = dados.get("tempo_total_s")
        treino.finalizado_em = datetime.now(UTC)

        # `melhor_epoca` sai do jsonl, nunca do checkpoint (§7, invariante 7).
        calculada = self._melhor_epoca(sessao, treino.id)
        treino.melhor_epoca = calculada or dados.get("melhor_epoca")

        sessao.commit()
        self._processos.pop(treino.id, None)
        self._offsets.pop(treino.id, None)
        log.info("treino %s -> %s (melhor epoca %s)", treino.id, status, treino.melhor_epoca)

    def _melhor_epoca(self, sessao: Session, treino_id: int) -> int | None:
        """argmax de fitness sobre as epocas reais (ignora as linhas de final_eval)."""
        epocas = list(
            sessao.scalars(
                select(TreinoEpoca).where(
                    TreinoEpoca.treino_id == treino_id,
                    TreinoEpoca.final_eval.is_(False),
                )
            ).all()
        )
        if not epocas:
            return None

        def pontuacao(e: TreinoEpoca) -> float:
            if e.fitness is not None:
                return e.fitness
            return PESO_MAP50 * (e.map50 or 0.0) + PESO_MAP50_95 * (e.map50_95 or 0.0)

        return max(epocas, key=pontuacao).epoca

    # ---- jobs (avaliar / exportar / predizer) ---------------------------

    MODULOS_JOB = {
        TipoJob.avaliar: "app.workers.evaluate",
    }

    def _tick_jobs(self, sessao: Session, *, treino_ativo: bool) -> None:
        for job in sessao.scalars(select(Job).where(Job.status == StatusJob.executando)).all():
            self._acompanhar_job(sessao, job)

        em_curso = sessao.scalar(
            select(func.count(Job.id)).where(Job.status == StatusJob.executando)
        )
        if em_curso:
            return  # 1 job por vez alem do treino

        proximo = sessao.scalars(
            select(Job).where(Job.status == StatusJob.na_fila).order_by(Job.id)
        ).first()
        if proximo is not None:
            self._lancar_job(sessao, proximo, treino_ativo=treino_ativo)

    def _lancar_job(self, sessao: Session, job: Job, *, treino_ativo: bool) -> None:
        modulo = self.MODULOS_JOB.get(job.tipo)
        if modulo is None:
            job.status = StatusJob.falhou
            job.erro = f"tipo de job '{job.tipo.value}' ainda nao implementado"
            job.finalizado_em = datetime.now(UTC)
            sessao.commit()
            return

        pasta = Path(job.pasta)
        pasta.mkdir(parents=True, exist_ok=True)
        parametros = dict(job.params_json)
        if treino_ativo:
            parametros["device"] = "cpu"
        (pasta / "params.json").write_text(
            json.dumps(parametros, ensure_ascii=False, indent=2), encoding="utf-8"
        )

        cfg = obter_config()
        flags = 0
        if sys.platform == "win32":
            flags = subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.CREATE_NO_WINDOW
        try:
            registro = open(pasta / "job.log", "a", encoding="utf-8", errors="replace")  # noqa: SIM115
            processo = subprocess.Popen(
                [sys.executable, "-m", modulo, "--pasta", str(pasta)],
                cwd=str(PASTA_PESOS),
                stdout=registro,
                stderr=subprocess.STDOUT,
                creationflags=flags,
                env={
                    **os.environ,
                    "PYTHONUNBUFFERED": "1",
                    "PYTHONPATH": str(RAIZ_BACKEND),
                    "YOLO_CONFIG_DIR": str(cfg.YOLO_CONFIG_DIR),
                },
            )
        except OSError as excecao:
            job.status = StatusJob.falhou
            job.erro = f"nao foi possivel lancar o job: {excecao}"
            job.finalizado_em = datetime.now(UTC)
            sessao.commit()
            return

        self._processos_job[job.id] = processo
        job.pid = processo.pid
        try:
            job.pid_create_time = psutil.Process(processo.pid).create_time()
        except psutil.Error:
            job.pid_create_time = None
        job.status = StatusJob.executando
        sessao.commit()
        log.info("job %s (%s) lancado (pid %s)", job.id, job.tipo.value, processo.pid)

    def _acompanhar_job(self, sessao: Session, job: Job) -> None:
        concluido = Path(job.pasta) / "done.json"
        if concluido.exists():
            try:
                dados = json.loads(concluido.read_bytes())
            except (OSError, ValueError):
                return
            job.status = (
                StatusJob.concluido if dados.get("status") == "concluido" else StatusJob.falhou
            )
            job.resultado_json = dados
            job.erro = dados.get("erro")
            job.progresso = 1.0
            job.finalizado_em = datetime.now(UTC)
            sessao.commit()
            self._processos_job.pop(job.id, None)
            return

        processo = self._processos_job.get(job.id)
        morreu = (
            processo.poll() is not None
            if processo is not None
            else (job.pid is None or not psutil.pid_exists(job.pid))
        )
        if morreu:
            job.status = StatusJob.falhou
            job.erro = "processo encerrado inesperadamente; veja job.log"
            job.finalizado_em = datetime.now(UTC)
            sessao.commit()

    # ---- cancelamento --------------------------------------------------

    def cancelar(self, treino: Treino, *, forcar: bool = False) -> None:
        """Suave: cria CANCEL e o worker para no fim da epoca, salvando o best.pt.
        Forcado: mata o processo e a arvore de filhos."""
        pasta = Path(treino.pasta)
        pasta.mkdir(parents=True, exist_ok=True)
        (pasta / "CANCEL").write_text("cancelado pela interface", encoding="utf-8")
        if not forcar:
            return

        processo = self._processos.get(treino.id)
        pid = processo.pid if processo else treino.pid
        if pid is None:
            return
        try:
            alvo = psutil.Process(pid)
            for filho in alvo.children(recursive=True):
                filho.kill()
            alvo.kill()
        except psutil.Error:
            log.exception("forcar parada do treino %s", treino.id)

    def orfaos(self, sessao: Session) -> list[Treino]:
        """Treinos marcados `executando` cujo processo nao existe mais.

        Acontece quando a API cai no meio de um treino; sem isso o card Ambiente
        mostraria um treino eterno e a fila nunca andaria.
        """
        return [
            t
            for t in sessao.scalars(
                select(Treino).where(Treino.status == StatusTreino.executando)
            ).all()
            if self._morreu(t)
        ]


def _epoca_de(treino_id: int, dados: dict) -> TreinoEpoca:
    """Traduz uma linha do jsonl para a tabela, tolerando chaves ausentes."""

    def numero(*nomes: str) -> float | None:
        for nome in nomes:
            if nome in dados and dados[nome] is not None:
                try:
                    return float(dados[nome])
                except (TypeError, ValueError):
                    continue
        return None

    return TreinoEpoca(
        treino_id=treino_id,
        epoca=int(dados.get("epoca", 0)),
        final_eval=bool(dados.get("final_eval")),
        train_box=numero("train/box_loss"),
        train_cls=numero("train/cls_loss"),
        train_dfl=numero("train/dfl_loss"),
        val_box=numero("val/box_loss"),
        val_cls=numero("val/cls_loss"),
        val_dfl=numero("val/dfl_loss"),
        precision=numero("metrics/precision(B)", "precision"),
        recall=numero("metrics/recall(B)", "recall"),
        map50=numero("metrics/mAP50(B)", "map50"),
        map50_95=numero("metrics/mAP50-95(B)", "map50_95"),
        fitness=numero("fitness"),
        lr=numero("lr/pg0", "lr"),
        tempo_s=numero("tempo_s"),
    )


scheduler = TrainingScheduler()
