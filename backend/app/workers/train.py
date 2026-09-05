"""Worker de treino: processo CUDA separado (§10).

Regras que este arquivo obedece e que nao sao negociaveis:

1. **Nao abre o banco.** Tudo o que precisa vem de `params.json`; tudo o que
   produz sai como arquivo. So a API escreve no SQLite (§7, invariante 6).
2. **Telemetria e best-effort.** Nenhum callback pode levantar excecao. Um erro
   ao gravar progresso nao pode derrubar um treino de 18 minutos - foi assim que
   o `os.replace` do Windows virou risco registrado no §19.
3. **`melhor_epoca` nunca vem do checkpoint.** O `final_eval()` do Ultralytics
   roda `strip_optimizer` ANTES do `on_train_end`, e o checkpoint fica com
   `epoch=-1`. A verdade esta no `epochs.jsonl`.

Uso: `python -m app.workers.train --pasta <run>`
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import sys
import time
from pathlib import Path

log = logging.getLogger("treino")

TENTATIVAS_REPLACE = 5
ESPERA_REPLACE_S = 0.03
THROTTLE_PROGRESSO_S = 0.5


def escrever(pasta: Path, nome: str, obj: dict) -> None:
    """Escrita atomica que tolera leitor concorrente no Windows.

    `os.replace` falha com WinError 5/32 quando o scheduler esta com o arquivo
    aberto. Tentamos algumas vezes e, se ainda assim falhar, ENGOLIMOS: perder
    uma atualizacao de progresso e aceitavel, perder o treino nao e.
    """
    temporario = pasta / f"{nome}.tmp"
    try:
        temporario.write_text(json.dumps(obj), encoding="utf-8")
    except OSError:
        log.warning("nao consegui escrever %s.tmp", nome)
        return

    for _ in range(TENTATIVAS_REPLACE):
        try:
            os.replace(temporario, pasta / nome)
            return
        except PermissionError:
            time.sleep(ESPERA_REPLACE_S)
        except OSError:
            break
    log.warning("progresso nao gravado: %s", nome)


def _seguro(fn):
    """Decorator: excecao de telemetria vira log, nunca sobe para o trainer."""

    def envolvido(trainer):
        try:
            fn(trainer)
        except Exception:
            log.exception("callback %s falhou", fn.__name__)

    return envolvido


def _float(valor) -> float | None:
    try:
        return float(valor)
    except (TypeError, ValueError):
        return None


def executar(pasta: Path) -> int:
    parametros = json.loads((pasta / "params.json").read_text(encoding="utf-8"))

    import torch
    import ultralytics
    from ultralytics import YOLO

    # Orcamento de VRAM medido, nao estimado: recusa ANTES de alocar (§19).
    if parametros["device"] != "cpu":
        if not torch.cuda.is_available():
            escrever(pasta, "done.json", {"status": "falhou", "erro": "CUDA indisponivel"})
            return 2
        livre, _ = torch.cuda.mem_get_info()
        minimo = parametros.get("vram_min_bytes", 0)
        if livre < minimo:
            escrever(
                pasta,
                "done.json",
                {
                    "status": "falhou",
                    "erro": (
                        f"VRAM livre {livre / 1e9:.1f} GB abaixo do minimo "
                        f"{minimo / 1e9:.1f} GB deste preset. Feche o que estiver "
                        "usando a GPU ou escolha um preset menor."
                    ),
                },
            )
            return 2

    estado: dict = {
        "batch": 0,
        "batches": 0,
        "ultimo_progresso": 0.0,
        "epocas_vistas": set(),
        "melhor_epoca": None,
        "inicio": time.time(),
    }

    @_seguro
    def on_train_epoch_start(trainer):
        estado["batch"] = 0
        estado["batches"] = len(trainer.train_loader)

    @_seguro
    def on_train_batch_end(trainer):
        # O BaseTrainer nao expoe `batch_i`, entao contamos aqui.
        estado["batch"] += 1
        agora = time.time()
        if agora - estado["ultimo_progresso"] < THROTTLE_PROGRESSO_S:
            return
        estado["ultimo_progresso"] = agora
        escrever(
            pasta,
            "progress.json",
            {
                "epoca": trainer.epoch + 1,
                "epochs": trainer.epochs,
                "batch": estado["batch"],
                "batches": estado["batches"],
                "losses": trainer.tloss.tolist() if trainer.tloss is not None else [],
                "gpu_mem_gb": (
                    torch.cuda.max_memory_reserved() / 1e9 if torch.cuda.is_available() else 0.0
                ),
                "ts": agora,
            },
        )

    @_seguro
    def on_train_epoch_end(trainer):
        if (pasta / "CANCEL").exists():
            trainer.stop = True

    @_seguro
    def on_fit_epoch_end(trainer):
        epoca = trainer.epoch + 1
        # O trainer dispara este callback de novo ao validar o best.pt no fim.
        final_eval = epoca in estado["epocas_vistas"]
        if not final_eval:
            estado["epocas_vistas"].add(epoca)
            if trainer.fitness is not None and trainer.fitness == trainer.best_fitness:
                estado["melhor_epoca"] = epoca

        linha = {
            "epoca": epoca,
            "final_eval": final_eval,
            "fitness": _float(trainer.fitness) or 0.0,
            "best_fitness": _float(trainer.best_fitness) or 0.0,
            "ts": time.time(),
        }
        try:
            linha.update(trainer.label_loss_items(trainer.tloss, prefix="train"))
        except Exception:
            log.exception("label_loss_items")
        try:
            linha.update({k: _float(v) for k, v in (trainer.metrics or {}).items()})
        except Exception:
            log.exception("metrics")

        # Append nunca conflita com leitura concorrente.
        with open(pasta / "epochs.jsonl", "a", encoding="utf-8") as arquivo:
            arquivo.write(json.dumps(linha) + "\n")

    @_seguro
    def on_train_end(trainer):
        escrever(
            pasta,
            "done.json",
            {
                "status": "cancelado" if (pasta / "CANCEL").exists() else "concluido",
                "best": str(getattr(trainer, "best", "")),
                "last": str(getattr(trainer, "last", "")),
                "save_dir": str(trainer.save_dir),
                "melhor_epoca": estado["melhor_epoca"],
                "metricas_best": {k: _float(v) for k, v in (trainer.metrics or {}).items()},
                "tempo_total_s": time.time() - estado["inicio"],
                "versoes": {
                    "ultralytics": ultralytics.__version__,
                    "torch": torch.__version__,
                    "gpu": (torch.cuda.get_device_name(0) if torch.cuda.is_available() else "cpu"),
                },
            },
        )

    modelo = YOLO(parametros["pesos_iniciais"])
    for evento, funcao in {
        "on_train_epoch_start": on_train_epoch_start,
        "on_train_batch_end": on_train_batch_end,
        "on_train_epoch_end": on_train_epoch_end,
        "on_fit_epoch_end": on_fit_epoch_end,
        "on_train_end": on_train_end,
    }.items():
        modelo.add_callback(evento, funcao)

    try:
        modelo.train(
            data=parametros["data_yaml"],
            epochs=parametros["epochs"],
            imgsz=parametros["imgsz"],
            batch=parametros["batch"],
            device=parametros["device"],
            # workers=0 evita o spawn de DataLoader no Windows; `cache="ram"` compensa.
            workers=0,
            amp=True,
            cache="ram",
            patience=parametros.get("patience", 25),
            seed=parametros.get("seed", 0),
            deterministic=True,
            project=str(pasta),
            name="train",
            exist_ok=True,
            plots=parametros.get("plots", True),
            pretrained=True,
            close_mosaic=parametros.get("close_mosaic", 10),
            verbose=True,
            **parametros.get("augment", {}),
        )
    except Exception as excecao:
        escrever(pasta, "done.json", {"status": "falhou", "erro": repr(excecao)})
        raise

    return 0


def main() -> None:
    from multiprocessing import freeze_support

    freeze_support()

    analisador = argparse.ArgumentParser(description="Worker de treino YOLO.")
    analisador.add_argument("--pasta", type=Path, required=True)
    argumentos = analisador.parse_args()

    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s", stream=sys.stdout
    )
    sys.exit(executar(argumentos.pasta))


if __name__ == "__main__":
    main()
