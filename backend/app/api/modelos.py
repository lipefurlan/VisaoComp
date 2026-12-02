"""Modelos: promocao, ativacao, avaliacao e historico de implantacao (§6.6, §6.7)."""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.projetos import _do_usuario
from app.core.rbac import exigir_perfis, usuario_atual
from app.core.storage import pasta_projeto
from app.db import obter_sessao
from app.models.dataset import Dataset
from app.models.modelo import Avaliacao, Implantacao, Job, Modelo, StatusJob, TipoJob
from app.models.treino import Treino
from app.models.usuario import Usuario
from app.schemas.modelos import (
    AtivarEntrada,
    AvaliacaoEntrada,
    AvaliacaoSaida,
    ImplantacaoSaida,
    ModeloSaida,
    PromoverEntrada,
)
from app.services import modelos as servico

roteador = APIRouter(prefix="/projetos/{projeto_id}", tags=["modelos"])


def _modelo_do_usuario(
    sessao: Session, projeto_id: int, modelo_id: int, usuario: Usuario
) -> tuple[Modelo, object]:
    projeto = _do_usuario(sessao, projeto_id, usuario)
    modelo = sessao.scalars(
        select(Modelo).where(Modelo.id == modelo_id, Modelo.projeto_id == projeto.id)
    ).first()
    if modelo is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Modelo nao encontrado")
    return modelo, projeto


@roteador.post("/modelos", response_model=ModeloSaida, status_code=status.HTTP_201_CREATED)
def promover(
    projeto_id: int,
    dados: PromoverEntrada,
    sessao: Session = Depends(obter_sessao),
    usuario: Usuario = Depends(exigir_perfis("admin", "supervisor")),
) -> Modelo:
    """Promove o `best.pt` de um treino concluido a modelo versionado."""
    projeto = _do_usuario(sessao, projeto_id, usuario)
    treino = sessao.scalars(
        select(Treino).where(Treino.id == dados.treino_id, Treino.projeto_id == projeto.id)
    ).first()
    if treino is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Treino nao encontrado neste projeto")

    try:
        modelo = servico.promover(sessao, projeto, treino, usuario.empresa.slug, nome=dados.nome)
    except servico.PromocaoInvalida as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc

    if dados.ativar:
        servico.ativar(
            sessao, projeto, modelo, usuario_id=usuario.id, motivo=dados.motivo or "promocao"
        )
    sessao.commit()
    return modelo


@roteador.get("/modelos", response_model=list[ModeloSaida])
def listar(
    projeto_id: int,
    incluir_ocultos: bool = Query(default=False, description="Traz tambem os ocultos"),
    sessao: Session = Depends(obter_sessao),
    usuario: Usuario = Depends(usuario_atual),
) -> list[ModeloSaida]:
    projeto = _do_usuario(sessao, projeto_id, usuario)
    consulta = select(Modelo).where(Modelo.projeto_id == projeto.id)
    if not incluir_ocultos:
        consulta = consulta.where(Modelo.oculto.is_(False))
    modelos = sessao.scalars(consulta.order_by(Modelo.versao.desc())).all()
    return [_saida(m, projeto) for m in modelos]


def _saida(modelo: Modelo, projeto) -> ModeloSaida:
    return ModeloSaida(
        **{c.name: getattr(modelo, c.name) for c in Modelo.__table__.columns},
        ativo=(modelo.id == projeto.modelo_ativo_id),
    )


@roteador.post("/modelos/{modelo_id}/ativar", response_model=ImplantacaoSaida)
def ativar(
    projeto_id: int,
    modelo_id: int,
    dados: AtivarEntrada,
    sessao: Session = Depends(obter_sessao),
    usuario: Usuario = Depends(exigir_perfis("admin", "supervisor")),
) -> Implantacao:
    """Troca o modelo ativo. Rollback e so ativar a versao anterior."""
    modelo, projeto = _modelo_do_usuario(sessao, projeto_id, modelo_id, usuario)
    try:
        implantacao = servico.ativar(
            sessao, projeto, modelo, usuario_id=usuario.id, motivo=dados.motivo
        )
    except servico.PromocaoInvalida as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc
    sessao.commit()
    return implantacao


@roteador.post("/modelos/{modelo_id}/ocultar", response_model=ModeloSaida)
def ocultar(
    projeto_id: int,
    modelo_id: int,
    sessao: Session = Depends(obter_sessao),
    usuario: Usuario = Depends(exigir_perfis("admin", "supervisor")),
) -> ModeloSaida:
    """Some com o modelo das listas sem apagar arquivo nem historico.

    Se for o ativo, o projeto fica sem modelo ativo.
    """
    modelo, projeto = _modelo_do_usuario(sessao, projeto_id, modelo_id, usuario)
    servico.ocultar(sessao, projeto, modelo)
    sessao.commit()
    return _saida(modelo, projeto)


@roteador.post("/modelos/{modelo_id}/reexibir", response_model=ModeloSaida)
def reexibir(
    projeto_id: int,
    modelo_id: int,
    sessao: Session = Depends(obter_sessao),
    usuario: Usuario = Depends(exigir_perfis("admin", "supervisor")),
) -> ModeloSaida:
    modelo, projeto = _modelo_do_usuario(sessao, projeto_id, modelo_id, usuario)
    servico.reexibir(sessao, projeto, modelo)
    sessao.commit()
    return _saida(modelo, projeto)


@roteador.get("/implantacoes", response_model=list[ImplantacaoSaida])
def historico(
    projeto_id: int,
    sessao: Session = Depends(obter_sessao),
    usuario: Usuario = Depends(usuario_atual),
) -> list[Implantacao]:
    projeto = _do_usuario(sessao, projeto_id, usuario)
    return list(
        sessao.scalars(
            select(Implantacao)
            .where(Implantacao.projeto_id == projeto.id)
            .order_by(Implantacao.inicio.desc())
        ).all()
    )


@roteador.post(
    "/modelos/{modelo_id}/avaliar",
    response_model=dict,
    status_code=status.HTTP_202_ACCEPTED,
)
def avaliar(
    projeto_id: int,
    modelo_id: int,
    dados: AvaliacaoEntrada,
    sessao: Session = Depends(obter_sessao),
    usuario: Usuario = Depends(exigir_perfis("admin", "supervisor")),
) -> dict:
    """Enfileira `model.val` sobre uma particao. O resultado vira uma `Avaliacao`.

    Avaliar na particao `test` exige confirmacao: ela e congelada e vale uma vez
    (§6.4). Gastar o teste sem querer nao tem desfazer.
    """
    modelo, projeto = _modelo_do_usuario(sessao, projeto_id, modelo_id, usuario)
    dataset = sessao.scalars(
        select(Dataset).where(Dataset.id == dados.dataset_id, Dataset.projeto_id == projeto.id)
    ).first()
    if dataset is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Dataset nao encontrado neste projeto")

    if dados.particao == "test":
        if dataset.n_teste == 0:
            raise HTTPException(status.HTTP_409_CONFLICT, "Este dataset nao tem particao de teste")
        if not dados.confirmar_teste:
            raise HTTPException(
                status.HTTP_409_CONFLICT,
                "A particao de teste e congelada e deve ser usada uma unica vez. "
                "Repita com confirmar_teste=true se e realmente a avaliacao final.",
            )

    pasta = (
        pasta_projeto(usuario.empresa.slug, projeto.slug)
        / "runs"
        / f"aval-m{modelo.id}-d{dataset.id}-{dados.particao}"
    )
    pasta.mkdir(parents=True, exist_ok=True)

    job = Job(
        empresa_id=usuario.empresa_id,
        projeto_id=projeto.id,
        criado_por=usuario.id,
        tipo=TipoJob.avaliar,
        pasta=str(pasta),
        params_json={
            "pesos": str(servico.caminho_pesos(modelo)),
            "data_yaml": str(Path(sessao.get(Dataset, dataset.id).data_yaml)),
            "particao": dados.particao,
            "conf": dados.conf,
            "iou": dados.iou,
            "device": dados.device or "0",
            "indices_defeito": servico.indices_de_defeito(projeto),
            "modelo_id": modelo.id,
            "dataset_id": dataset.id,
        },
    )
    # O worker recebe o caminho absoluto do data.yaml.
    from app.core.storage import absoluto

    job.params_json = {**job.params_json, "data_yaml": str(absoluto(dataset.data_yaml))}

    sessao.add(job)
    sessao.commit()
    return {"job_id": job.id, "status": job.status.value}


@roteador.get("/avaliacoes", response_model=list[AvaliacaoSaida])
def listar_avaliacoes(
    projeto_id: int,
    sessao: Session = Depends(obter_sessao),
    usuario: Usuario = Depends(usuario_atual),
) -> list[Avaliacao]:
    projeto = _do_usuario(sessao, projeto_id, usuario)
    return list(
        sessao.scalars(
            select(Avaliacao)
            .join(Modelo, Modelo.id == Avaliacao.modelo_id)
            .where(Modelo.projeto_id == projeto.id)
            .order_by(Avaliacao.criado_em.desc())
        ).all()
    )


@roteador.get("/jobs/{job_id}", response_model=dict)
def ver_job(
    projeto_id: int,
    job_id: int,
    sessao: Session = Depends(obter_sessao),
    usuario: Usuario = Depends(usuario_atual),
) -> dict:
    """Estado do job e, quando concluido, a `Avaliacao` que ele gerou."""
    projeto = _do_usuario(sessao, projeto_id, usuario)
    job = sessao.scalars(
        select(Job).where(
            Job.id == job_id,
            Job.projeto_id == projeto.id,
            Job.empresa_id == usuario.empresa_id,
        )
    ).first()
    if job is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Job nao encontrado")

    avaliacao_id = None
    if job.status is StatusJob.concluido and job.tipo is TipoJob.avaliar:
        avaliacao_id = _materializar_avaliacao(sessao, job, projeto, usuario)

    return {
        "id": job.id,
        "tipo": job.tipo.value,
        "status": job.status.value,
        "progresso": job.progresso,
        "erro": job.erro,
        "resultado": job.resultado_json,
        "avaliacao_id": avaliacao_id,
    }


def _materializar_avaliacao(sessao: Session, job: Job, projeto, usuario: Usuario) -> int | None:
    """Cria a `Avaliacao` a partir do `done.json` do job, uma unica vez."""
    ja = sessao.scalars(
        select(Avaliacao).where(
            Avaliacao.modelo_id == job.params_json["modelo_id"],
            Avaliacao.dataset_id == job.params_json["dataset_id"],
            Avaliacao.particao == job.params_json["particao"],
        )
    ).first()
    if ja is not None:
        return ja.id

    modelo = sessao.get(Modelo, job.params_json["modelo_id"])
    dataset = sessao.get(Dataset, job.params_json["dataset_id"])
    if modelo is None or dataset is None:
        return None

    contaminado, motivos = servico.detectar_contaminacao(
        sessao, modelo, dataset, job.params_json["particao"]
    )
    resultado = job.resultado_json

    avaliacao = Avaliacao(
        modelo_id=modelo.id,
        dataset_id=dataset.id,
        particao=job.params_json["particao"],
        conf=job.params_json.get("conf", 0.001),
        iou=job.params_json.get("iou", 0.7),
        metricas_json=resultado.get("metricas", {}),
        por_classe_json=resultado.get("por_classe", {}),
        velocidade_json=resultado.get("velocidade", {}),
        conf_sugerida=resultado.get("conf_sugerida"),
        pasta=resultado.get("pasta_artefatos"),
        contaminado=contaminado,
        rigor_json=motivos,
        criado_por=usuario.id,
    )
    sessao.add(avaliacao)
    sessao.commit()
    return avaliacao.id
