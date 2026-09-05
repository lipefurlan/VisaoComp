"""Worker de avaliacao: `model.val` num processo separado (§6.6).

Mesmas regras do worker de treino: nao abre o banco, le `params.json`, escreve
`done.json`. Roda separado porque carregar um modelo CUDA num processo web
segura VRAM que o treino vai precisar depois.

Alem das metricas, calcula a `conf_sugerida`: o limiar onde o F1 das classes de
defeito e maximo. E o numero que a tela de inspecao adota como padrao - escolher
0,5 no olho e o que faz a demo perder peca ou disparar falso alarme.
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
import time
from pathlib import Path

log = logging.getLogger("avaliacao")

# Varredura de limiares para a curva F1. Passo de 0,01 e o do proprio Ultralytics.
LIMIARES = [round(0.01 * i, 2) for i in range(1, 100)]


def _f1(precisao: float, revocacao: float) -> float:
    soma = precisao + revocacao
    return 0.0 if soma == 0 else 2 * precisao * revocacao / soma


def conf_sugerida(metricas, indices_defeito: list[int]) -> float | None:
    """argmax de F1 sobre as classes marcadas `eh_defeito` (§3.1).

    O Ultralytics ja calcula as curvas P(conf) e R(conf) por classe; aqui so
    escolhemos o ponto. Sem classe de defeito no dataset, nao ha o que sugerir.
    """
    try:
        curva_p = metricas.box.p_curve  # (n_classes, n_limiares)
        curva_r = metricas.box.r_curve
        eixo = list(metricas.box.px)
    except AttributeError:
        return None

    presentes = [i for i in indices_defeito if i < len(curva_p)]
    if not presentes:
        return None

    melhor_valor, melhor_conf = -1.0, None
    for passo in range(len(eixo)):
        f1s = [_f1(float(curva_p[i][passo]), float(curva_r[i][passo])) for i in presentes]
        media = sum(f1s) / len(f1s)
        if media > melhor_valor:
            melhor_valor, melhor_conf = media, float(eixo[passo])
    return round(melhor_conf, 3) if melhor_conf is not None else None


def executar(pasta: Path) -> int:
    parametros = json.loads((pasta / "params.json").read_text(encoding="utf-8"))
    inicio = time.time()

    try:
        import torch
        from ultralytics import YOLO

        if parametros["device"] != "cpu" and not torch.cuda.is_available():
            parametros["device"] = "cpu"
            log.warning("CUDA indisponivel; avaliando em CPU")

        modelo = YOLO(parametros["pesos"])
        metricas = modelo.val(
            data=parametros["data_yaml"],
            split=parametros["particao"],
            imgsz=parametros.get("imgsz", 640),
            batch=parametros.get("batch", 8),
            conf=parametros.get("conf", 0.001),
            iou=parametros.get("iou", 0.7),
            device=parametros["device"],
            workers=0,
            plots=True,
            project=str(pasta),
            name="val",
            exist_ok=True,
            verbose=False,
        )

        nomes = modelo.names or {}
        por_classe: dict[str, dict[str, float]] = {}
        for posicao, indice in enumerate(metricas.box.ap_class_index):
            p, r, ap50, ap = metricas.box.class_result(posicao)
            por_classe[str(nomes.get(int(indice), indice))] = {
                "precisao": float(p),
                "revocacao": float(r),
                "map50": float(ap50),
                "map50_95": float(ap),
            }

        resultado = {
            "status": "concluido",
            "metricas": {
                "precisao": float(metricas.box.mp),
                "revocacao": float(metricas.box.mr),
                "map50": float(metricas.box.map50),
                "map50_95": float(metricas.box.map),
            },
            "por_classe": por_classe,
            "velocidade": {k: float(v) for k, v in (metricas.speed or {}).items()},
            "conf_sugerida": conf_sugerida(metricas, parametros.get("indices_defeito", [])),
            "pasta_artefatos": str(pasta / "val"),
            "device": parametros["device"],
            "tempo_total_s": time.time() - inicio,
        }
    except Exception as excecao:
        log.exception("avaliacao falhou")
        resultado = {"status": "falhou", "erro": repr(excecao)}

    (pasta / "done.json").write_text(json.dumps(resultado, ensure_ascii=False), encoding="utf-8")
    return 0 if resultado["status"] == "concluido" else 2


def main() -> None:
    from multiprocessing import freeze_support

    freeze_support()
    analisador = argparse.ArgumentParser(description="Worker de avaliacao YOLO.")
    analisador.add_argument("--pasta", type=Path, required=True)
    argumentos = analisador.parse_args()

    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s", stream=sys.stdout
    )
    sys.exit(executar(argumentos.pasta))


if __name__ == "__main__":
    main()
