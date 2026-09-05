"""Fila de treino: presets, disparo, progresso por SSE e cancelamento (§8, §10)."""

from __future__ import annotations

import asyncio
import contextlib
import json
import re
import unicodedata
from datetime import UTC, datetime
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select, update
from sqlalchemy.orm import Session
from sse_starlette.sse import EventSourceResponse

from app.api.projetos import _do_usuario
from app.core.gpu import ler_ambiente
from app.core.rbac import exigir_perfis, usuario_atual
from app.core.storage import pasta_projeto
from app.db import SessionLocal, obter_sessao
from app.models.dataset import Dataset
from app.models.treino import StatusTreino, Treino
from app.models.usuario import Usuario
from app.schemas.treinos import (
    PresetSaida,
    TreinoEntrada,
    TreinoEpocaSaida,
    TreinoSaida,
)
from app.services.training_scheduler import scheduler

roteador = APIRouter(prefix="/projetos/{projeto_id}/treinos", tags=["treinos"])

# VRAM minima medida, nao estimada: o autobatch do Ultralytics decide tarde
# demais, ja com memoria alocada (§10, §19).
PRESETS = {
    "rapido": {
        "rotulo": "Rápido",
        "descricao": "yolo11n, 8 épocas. Para a demonstração ao vivo: ~2–3 min.",
        "modelo_base": "yolo11n.pt",
        "epochs": 8,
        "imgsz": 640,
        "batch": 16,
        "vram_min_bytes": int(2.5e9),
        # Sem gráficos e mosaico fechando cedo: com 8 épocas, o close_mosaic
        # padrão de 10 nunca fecharia (epoch == epochs - 10 daria -2).
        "plots": False,
        "close_mosaic": 2,
    },
    "padrao": {
        "rotulo": "Padrão",
        "descricao": "yolo11s, 60 épocas. O preset dos runs oficiais: ~12–18 min.",
        "modelo_base": "yolo11s.pt",
        "epochs": 60,
        "imgsz": 640,
        "batch": 16,
        "vram_min_bytes": int(4.5e9),
        "plots": True,
        "close_mosaic": 10,
    },
    "preciso": {
        "rotulo": "Preciso",
        "descricao": "yolo11m, 80 épocas, batch 4. Cabe apertado nos 6 GB.",
        "modelo_base": "yolo11m.pt",
        "epochs": 80,
        "imgsz": 640,
        "batch": 4,
        "vram_min_bytes": int(5.0e9),
        "plots": True,
        "close_mosaic": 10,
    },
}


def _slug(texto: str) -> str:
    sem_acento = "".join(
        c for c in unicodedata.normalize("NFD", texto) if not unicodedata.combining(c)
    )
    return re.sub(r"[^a-z0-9]+", "-", sem_acento.lower()).strip("-")[:60] or "treino"


@roteador.get("/presets", response_model=list[PresetSaida])
def listar_presets(_: Usuario = Depends(usuario_atual)) -> list[PresetSaida]:
    ambiente = ler_ambiente()
    livre = (ambiente.vram_livre_gb or 0) * 1e9
    return [
        PresetSaida(
            chave=chave,
            rotulo=p["rotulo"],
            descricao=p["descricao"],
            modelo_base=p["modelo_base"],
            epochs=p["epochs"],
            batch=p["batch"],
            vram_min_gb=round(p["vram_min_bytes"] / 1e9, 1),
            cabe_agora=bool(ambiente.cuda_disponivel and livre >= p["vram_min_bytes"]),
        )
        for chave, p in PRESETS.items()
    ]


@roteador.post("", response_model=TreinoSaida, status_code=status.HTTP_202_ACCEPTED)
def criar(
    projeto_id: int,
    dados: TreinoEntrada,
    sessao: Session = Depends(obter_sessao),
    usuario: Usuario = Depends(exigir_perfis("admin", "supervisor")),
) -> Treino:
    projeto = _do_usuario(sessao, projeto_id, usuario)
    preset = PRESETS.get(dados.preset)
    if preset is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, f"Preset '{dados.preset}' nao existe")

    dataset = sessao.scalars(
        select(Dataset).where(Dataset.id == dados.dataset_id, Dataset.projeto_id == projeto.id)
    ).first()
    if dataset is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Dataset nao encontrado neste projeto")

    device = dados.device or "0"
    if device != "cpu":
        ambiente = ler_ambiente()
        if not ambiente.cuda_disponivel:
            raise HTTPException(
                status.HTTP_409_CONFLICT,
                f"GPU indisponivel: {ambiente.motivo_indisponivel}. "
                "Use device='cpu' para um treino lento de contingencia.",
            )
        livre = (ambiente.vram_livre_gb or 0) * 1e9
        if livre < preset["vram_min_bytes"]:
            raise HTTPException(
                status.HTTP_409_CONFLICT,
                f"VRAM livre {livre / 1e9:.1f} GB abaixo do minimo "
                f"{preset['vram_min_bytes'] / 1e9:.1f} GB do preset "
                f"'{preset['rotulo']}'. Feche o que estiver usando a GPU.",
            )

    epochs = dados.epochs or preset["epochs"]
    nome = dados.nome or f"{dataset.nome} · {preset['rotulo']} · seed {dados.seed}"
    if sessao.scalars(
        select(Treino).where(Treino.projeto_id == projeto.id, Treino.nome == nome)
    ).first():
        raise HTTPException(status.HTTP_409_CONFLICT, f"Ja existe um treino chamado '{nome}'")

    pasta = pasta_projeto(usuario.empresa.slug, projeto.slug) / "runs" / _slug(nome)
    pasta.mkdir(parents=True, exist_ok=True)

    pesos = str(Path(preset["modelo_base"]).name)
    treino = Treino(
        projeto_id=projeto.id,
        dataset_id=dataset.id,
        nome=nome,
        grupo_experimento=dados.grupo_experimento,
        modelo_base=preset["modelo_base"],
        pesos_iniciais=pesos,
        epochs=epochs,
        imgsz=preset["imgsz"],
        batch=dados.batch or preset["batch"],
        patience=dados.patience,
        seed=dados.seed,
        device=device,
        params_json={
            "vram_min_bytes": preset["vram_min_bytes"],
            "plots": preset["plots"],
            "close_mosaic": preset["close_mosaic"],
            "augment": {},
            "hash_dataset": dataset.hash_conteudo,
        },
        comando_equivalente=(
            f"yolo detect train data={dataset.data_yaml} model={pesos} "
            f"epochs={epochs} imgsz={preset['imgsz']} "
            f"batch={dados.batch or preset['batch']} device={device} seed={dados.seed}"
        ),
        pasta=str(pasta),
        agendar_para=dados.agendar_para,
        criado_por=usuario.id,
    )
    sessao.add(treino)
    sessao.commit()
    return treino


@roteador.get("", response_model=list[TreinoSaida])
def listar(
    projeto_id: int,
    sessao: Session = Depends(obter_sessao),
    usuario: Usuario = Depends(usuario_atual),
) -> list[Treino]:
    projeto = _do_usuario(sessao, projeto_id, usuario)
    return list(
        sessao.scalars(
            select(Treino).where(Treino.projeto_id == projeto.id).order_by(Treino.criado_em.desc())
        ).all()
    )


def _treino_do_usuario(
    sessao: Session, projeto_id: int, treino_id: int, usuario: Usuario
) -> Treino:
    projeto = _do_usuario(sessao, projeto_id, usuario)
    treino = sessao.scalars(
        select(Treino).where(Treino.id == treino_id, Treino.projeto_id == projeto.id)
    ).first()
    if treino is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Treino nao encontrado")
    return treino


@roteador.get("/{treino_id}", response_model=TreinoSaida)
def detalhar(
    projeto_id: int,
    treino_id: int,
    sessao: Session = Depends(obter_sessao),
    usuario: Usuario = Depends(usuario_atual),
) -> Treino:
    return _treino_do_usuario(sessao, projeto_id, treino_id, usuario)


@roteador.get("/{treino_id}/epocas", response_model=list[TreinoEpocaSaida])
def epocas(
    projeto_id: int,
    treino_id: int,
    sessao: Session = Depends(obter_sessao),
    usuario: Usuario = Depends(usuario_atual),
) -> list[TreinoEpocaSaida]:
    treino = _treino_do_usuario(sessao, projeto_id, treino_id, usuario)
    return [TreinoEpocaSaida.model_validate(e) for e in treino.epocas if not e.final_eval]


@roteador.post("/{treino_id}/cancelar", response_model=TreinoSaida)
def cancelar(
    projeto_id: int,
    treino_id: int,
    forcar: bool = False,
    sessao: Session = Depends(obter_sessao),
    usuario: Usuario = Depends(exigir_perfis("admin", "supervisor")),
) -> Treino:
    treino = _treino_do_usuario(sessao, projeto_id, treino_id, usuario)

    if treino.status is StatusTreino.na_fila:
        # UPDATE condicional, nao leitura-e-escrita. O scheduler roda em outra
        # thread com outra Session: entre o SELECT acima e o commit, ele pode ter
        # reivindicado este treino e lancado o subprocesso. Um `SET status=...`
        # simples sobrescreveria `executando` e o worker viraria orfao - vivo,
        # nunca mais acompanhado, com a fila andando por cima dele.
        alterou = sessao.execute(
            update(Treino)
            .where(Treino.id == treino.id, Treino.status == StatusTreino.na_fila)
            .values(status=StatusTreino.cancelado, finalizado_em=datetime.now(UTC))
        ).rowcount
        sessao.commit()
        sessao.refresh(treino)
        if alterou:
            return treino
        # Perdemos a corrida: ele ja esta executando. Segue pelo caminho abaixo.

    if treino.status is not StatusTreino.executando:
        raise HTTPException(status.HTTP_409_CONFLICT, f"Treino ja esta '{treino.status.value}'")
    scheduler.cancelar(treino, forcar=forcar)
    return treino


@roteador.get("/{treino_id}/progresso")
async def progresso(
    projeto_id: int,
    treino_id: int,
    usuario: Usuario = Depends(usuario_atual),
) -> EventSourceResponse:
    """SSE combinando `progress.json` (batch real) e o estado do banco (§10).

    Abre a propria sessao a cada leitura em vez de manter uma aberta pelo tempo
    todo do stream: uma sessao viva por minutos seguraria a conexao do SQLite e
    disputaria com o scheduler.
    """

    async def eventos():
        while True:
            with SessionLocal() as sessao:
                treino = sessao.get(Treino, treino_id)
                if treino is None or treino.projeto.empresa_id != usuario.empresa_id:
                    yield {"event": "erro", "data": json.dumps({"detail": "nao encontrado"})}
                    return

                carga = {
                    "status": treino.status.value,
                    "epoca_atual": treino.epoca_atual,
                    "epochs": treino.epochs,
                    "melhor_epoca": treino.melhor_epoca,
                    "erro": treino.erro,
                }
                arquivo = Path(treino.pasta) / "progress.json"
                if arquivo.exists():
                    # Se o worker esta trocando o arquivo agora, o proximo tick pega.
                    with contextlib.suppress(OSError, ValueError):
                        carga["progresso"] = json.loads(arquivo.read_bytes())
                terminal = treino.status not in {
                    StatusTreino.na_fila,
                    StatusTreino.executando,
                }

            yield {"event": "estado", "data": json.dumps(carga)}
            if terminal:
                return
            await asyncio.sleep(1.0)

    return EventSourceResponse(eventos())
