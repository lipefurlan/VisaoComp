"""Datasets versionados: previa, criacao, listagem e painel de rigor (§6.4, §8).

Rotas estaticas antes das parametrizadas no mesmo router (`/previa` antes de
`/{dataset_id}`), senao `previa` e lido como id e volta 422 (§8).
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.projetos import _do_usuario
from app.core.rbac import exigir_perfis, usuario_atual
from app.db import obter_sessao
from app.models.dataset import Dataset
from app.models.usuario import Usuario
from app.schemas.datasets import (
    DatasetEntrada,
    DatasetSaida,
    PreviaSaida,
    RigorSaida,
    SplitEntrada,
)
from app.services import datasets as servico
from app.services.split import SplitImpossivel

roteador = APIRouter(prefix="/projetos/{projeto_id}/datasets", tags=["datasets"])


@roteador.post("/previa", response_model=PreviaSaida)
def previa(
    projeto_id: int,
    dados: SplitEntrada,
    sessao: Session = Depends(obter_sessao),
    usuario: Usuario = Depends(usuario_atual),
) -> PreviaSaida:
    """Roda o split sem gravar nada: e onde o usuario ve o risco antes de decidir."""
    projeto = _do_usuario(sessao, projeto_id, usuario)
    try:
        resultado, imagens, _ = servico.calcular(
            sessao,
            projeto,
            modo=dados.modo,
            proporcao_treino=dados.proporcao_treino,
            seed=dados.seed,
            incluir_sem_rotulo=dados.incluir_sem_rotulo,
            sessoes_val=dados.sessoes_val,
            sessoes_teste=dados.sessoes_teste,
        )
    except SplitImpossivel as exc:
        # 422 e nao 400: o pedido esta bem formado, os dados e que nao permitem.
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc)) from exc

    return PreviaSaida(
        **servico.montar_previa(sessao, projeto, resultado, imagens, dados.modo).__dict__
    )


@roteador.post("", response_model=DatasetSaida, status_code=status.HTTP_201_CREATED)
def criar(
    projeto_id: int,
    dados: DatasetEntrada,
    sessao: Session = Depends(obter_sessao),
    usuario: Usuario = Depends(exigir_perfis("admin", "supervisor")),
) -> Dataset:
    projeto = _do_usuario(sessao, projeto_id, usuario)
    try:
        dataset = servico.criar(
            sessao,
            projeto,
            usuario.empresa.slug,
            modo=dados.modo,
            proporcao_treino=dados.proporcao_treino,
            seed=dados.seed,
            incluir_sem_rotulo=dados.incluir_sem_rotulo,
            sessoes_val=dados.sessoes_val,
            sessoes_teste=dados.sessoes_teste,
            nome=dados.nome,
            criado_por=usuario.id,
        )
    except SplitImpossivel as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc)) from exc

    sessao.commit()
    return dataset


@roteador.get("", response_model=list[DatasetSaida])
def listar(
    projeto_id: int,
    sessao: Session = Depends(obter_sessao),
    usuario: Usuario = Depends(usuario_atual),
) -> list[Dataset]:
    projeto = _do_usuario(sessao, projeto_id, usuario)
    return list(
        sessao.scalars(
            select(Dataset).where(Dataset.projeto_id == projeto.id).order_by(Dataset.versao.desc())
        ).all()
    )


def _dataset_do_usuario(
    sessao: Session, projeto_id: int, dataset_id: int, usuario: Usuario
) -> Dataset:
    projeto = _do_usuario(sessao, projeto_id, usuario)
    dataset = sessao.scalars(
        select(Dataset).where(Dataset.id == dataset_id, Dataset.projeto_id == projeto.id)
    ).first()
    if dataset is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Dataset nao encontrado")
    return dataset


@roteador.get("/{dataset_id}", response_model=DatasetSaida)
def detalhar(
    projeto_id: int,
    dataset_id: int,
    sessao: Session = Depends(obter_sessao),
    usuario: Usuario = Depends(usuario_atual),
) -> Dataset:
    return _dataset_do_usuario(sessao, projeto_id, dataset_id, usuario)


@roteador.get("/{dataset_id}/rigor", response_model=RigorSaida)
def rigor(
    projeto_id: int,
    dataset_id: int,
    sessao: Session = Depends(obter_sessao),
    usuario: Usuario = Depends(usuario_atual),
) -> RigorSaida:
    """O que a monografia precisa admitir sobre este dataset."""
    dataset = _dataset_do_usuario(sessao, projeto_id, dataset_id, usuario)
    n_sessoes = len(set(dataset.sessoes_val_json) | set(dataset.sessoes_teste_json)) or 0

    return RigorSaida(
        n_por_particao={
            "train": dataset.n_treino,
            "val": dataset.n_val,
            "test": dataset.n_teste,
        },
        caixas_por_classe=dataset.caixas_por_classe_json,
        sessoes_distintas=n_sessoes,
        tem_teste=dataset.n_teste > 0,
        limitacoes=dataset.limitacoes_json,
    )
