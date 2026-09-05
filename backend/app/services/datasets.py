"""Orquestracao da criacao de um dataset versionado (§6.4).

Aqui mora a ponte entre tres pecas que sao puras de proposito: o banco (quem tem
as imagens), `split.py` (quem decide as particoes) e `materializar.py` (quem
escreve a arvore em disco). Esta camada e a unica que conhece as tres.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.core.storage import absoluto, pasta_projeto, relativo
from app.models.dataset import Dataset, DatasetImagem, ModoSplit
from app.models.dataset import Particao as ParticaoBD
from app.models.imagem import Imagem, StatusImagem
from app.models.projeto import Projeto
from app.models.sessao import SessaoCaptura
from app.services import materializar as mat
from app.services import split as sp
from app.services.yolo import Caixa, escrever_caixas


@dataclass
class Previa:
    """Resultado de um split ainda nao gravado (§6.4, `POST /datasets/previa`)."""

    modo: str
    contagem: dict[str, int]
    caixas_por_classe: dict[str, dict[str, int]]
    sessoes_por_particao: dict[str, list[str]]
    sessoes_distintas: int
    limitacoes: list[str]
    seed_usada: int | None


def _carregar(sessao: Session, projeto: Projeto) -> tuple[list[Imagem], dict[int, str]]:
    imagens = list(
        sessao.scalars(
            select(Imagem)
            .where(Imagem.projeto_id == projeto.id)
            .options(selectinload(Imagem.anotacoes), selectinload(Imagem.sessao))
            .order_by(Imagem.id)
        ).all()
    )
    nomes = {c.class_id: c.nome for c in projeto.classes}
    return imagens, nomes


def _para_split(imagens: list[Imagem]) -> list[sp.ImagemParaSplit]:
    return [
        sp.ImagemParaSplit(
            id=i.id,
            sessao_id=i.sessao_id,
            chave_cena=i.sessao.chave_cena,
            classes=tuple(a.classe.class_id for a in i.anotacoes),
            sem_rotulo=i.status is StatusImagem.sem_rotulo,
            sem_objetos=i.sem_objetos,
        )
        for i in imagens
    ]


def calcular(
    sessao: Session,
    projeto: Projeto,
    *,
    modo: ModoSplit,
    proporcao_treino: float,
    seed: int,
    incluir_sem_rotulo: bool,
    sessoes_val: list[int] | None = None,
    sessoes_teste: list[int] | None = None,
) -> tuple[sp.Resultado, list[Imagem], dict[int, str]]:
    """Roda o split sem gravar nada. Levanta `SplitImpossivel` quando nao da."""
    imagens, nomes = _carregar(sessao, projeto)
    if not nomes:
        raise sp.SplitImpossivel(
            "o projeto nao tem classes definidas; importe um export YOLO ou "
            "cadastre as classes antes de criar um dataset"
        )

    candidatas = sp.elegiveis(_para_split(imagens), incluir_sem_rotulo=incluir_sem_rotulo)

    if modo is ModoSplit.por_sessao:
        resultado = sp.dividir_por_sessao(
            candidatas,
            proporcao_treino=proporcao_treino,
            sessoes_val=sessoes_val,
            sessoes_teste=sessoes_teste,
            seed=seed,
        )
    else:
        resultado = sp.dividir_aleatorio(candidatas, proporcao_treino=proporcao_treino, seed=seed)

    aproveitadas = [i for i in imagens if i.id in resultado.particoes]
    return resultado, aproveitadas, nomes


def montar_previa(
    sessao: Session,
    projeto: Projeto,
    resultado: sp.Resultado,
    imagens: list[Imagem],
    modo: ModoSplit,
) -> Previa:
    por_id = {i.id: i for i in imagens}
    caixas: dict[str, dict[str, int]] = {}
    sessoes: dict[str, set[str]] = {}

    for imagem_id, particao in resultado.particoes.items():
        imagem = por_id[imagem_id]
        alvo = caixas.setdefault(particao.value, {})
        for anotacao in imagem.anotacoes:
            alvo[anotacao.classe.nome] = alvo.get(anotacao.classe.nome, 0) + 1
        sessoes.setdefault(particao.value, set()).add(imagem.sessao.nome)

    return Previa(
        modo=modo.value,
        contagem=resultado.contagem(),
        caixas_por_classe=caixas,
        sessoes_por_particao={k: sorted(v) for k, v in sessoes.items()},
        sessoes_distintas=sp.contar_sessoes_distintas(_para_split(imagens)),
        limitacoes=resultado.limitacoes,
        seed_usada=resultado.seed_usada,
    )


def criar(
    sessao: Session,
    projeto: Projeto,
    empresa_slug: str,
    *,
    modo: ModoSplit,
    proporcao_treino: float = 0.8,
    seed: int = 0,
    incluir_sem_rotulo: bool = False,
    sessoes_val: list[int] | None = None,
    sessoes_teste: list[int] | None = None,
    nome: str | None = None,
    criado_por: int | None = None,
) -> Dataset:
    """Calcula o split, materializa a arvore e grava a versao."""
    resultado, imagens, nomes = calcular(
        sessao,
        projeto,
        modo=modo,
        proporcao_treino=proporcao_treino,
        seed=seed,
        incluir_sem_rotulo=incluir_sem_rotulo,
        sessoes_val=sessoes_val,
        sessoes_teste=sessoes_teste,
    )

    ultima = sessao.scalar(select(func.max(Dataset.versao)).where(Dataset.projeto_id == projeto.id))
    versao = (ultima or 0) + 1
    destino = pasta_projeto(empresa_slug, projeto.slug) / "datasets" / f"v{versao}"

    por_class_id = {c.id: c.class_id for c in projeto.classes}
    itens = [
        mat.ItemDataset(
            imagem_id=imagem.id,
            particao=sp.Particao(resultado.particoes[imagem.id].value),
            caminho_imagem=absoluto(imagem.arquivo),
            sha256=imagem.sha256,
            # Nome unico e estavel: o sha evita colisao entre sessoes diferentes
            # que tenham o mesmo nome de arquivo original.
            nome_arquivo=f"{imagem.sha256[:16]}.jpg",
            conteudo_label=escrever_caixas(
                [Caixa(por_class_id[a.classe_id], a.xc, a.yc, a.w, a.h) for a in imagem.anotacoes]
            ),
        )
        for imagem in imagens
    ]

    materializado = mat.materializar(itens, destino=destino, nomes_classes=nomes)

    caixas_por_classe: dict[str, int] = {}
    for imagem in imagens:
        for anotacao in imagem.anotacoes:
            nome_classe = anotacao.classe.nome
            caixas_por_classe[nome_classe] = caixas_por_classe.get(nome_classe, 0) + 1

    contagem = resultado.contagem()
    dataset = Dataset(
        projeto_id=projeto.id,
        versao=versao,
        nome=nome or f"v{versao} ({modo.value})",
        modo=modo,
        proporcao_treino=proporcao_treino,
        seed=resultado.seed_usada,
        incluir_sem_rotulo=incluir_sem_rotulo,
        sessoes_val_json=resultado.sessoes_val,
        sessoes_teste_json=resultado.sessoes_teste,
        n_treino=contagem["train"],
        n_val=contagem["val"],
        n_teste=contagem["test"],
        caixas_por_classe_json=caixas_por_classe,
        pasta=relativo(materializado.pasta),
        data_yaml=relativo(materializado.data_yaml),
        hash_conteudo=materializado.hash_conteudo,
        limitacoes_json=resultado.limitacoes,
        criado_por=criado_por,
    )
    sessao.add(dataset)
    sessao.flush()

    for imagem_id, particao in resultado.particoes.items():
        sessao.add(
            DatasetImagem(
                dataset_id=dataset.id,
                imagem_id=imagem_id,
                particao=ParticaoBD(particao.value),
            )
        )
    return dataset


def nomes_das_sessoes(sessao: Session, projeto: Projeto) -> dict[int, str]:
    return dict(
        sessao.execute(
            select(SessaoCaptura.id, SessaoCaptura.nome).where(
                SessaoCaptura.projeto_id == projeto.id
            )
        ).all()
    )


def caminho_data_yaml(dataset: Dataset) -> Path:
    return absoluto(dataset.data_yaml)
