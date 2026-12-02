"""Promocao, ativacao e deteccao de contaminacao (§6.7, §7).

A regra que sustenta a monografia inteira: um numero so pode ser citado como
resultado se o modelo nunca viu as imagens em que foi medido. Aqui isso vira
codigo - `detectar_contaminacao` compara os sha256 e a avaliacao nasce marcada.
"""

from __future__ import annotations

import hashlib
import shutil
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.storage import absoluto, pasta_projeto, relativo
from app.models.dataset import Dataset, DatasetImagem
from app.models.imagem import Imagem
from app.models.modelo import Implantacao, Modelo, OrigemModelo
from app.models.projeto import Projeto
from app.models.treino import StatusTreino, Treino


class PromocaoInvalida(Exception):
    pass


def _sha256_arquivo(caminho: Path) -> str:
    resumo = hashlib.sha256()
    with caminho.open("rb") as arquivo:
        for pedaco in iter(lambda: arquivo.read(1024 * 1024), b""):
            resumo.update(pedaco)
    return resumo.hexdigest()


def promover(
    sessao: Session,
    projeto: Projeto,
    treino: Treino,
    empresa_slug: str,
    *,
    nome: str | None = None,
) -> Modelo:
    """Copia o `best.pt` do run para `models/vN.pt` e registra a proveniencia.

    Copia, nao referencia: a pasta do run pode ser apagada para liberar espaco,
    e um modelo ativo apontando para arquivo inexistente quebraria a inspecao no
    meio do turno.
    """
    if treino.status is not StatusTreino.concluido:
        raise PromocaoInvalida(
            f"o treino esta '{treino.status.value}'; so um treino concluido pode ser promovido"
        )

    origem = Path(treino.pasta) / "train" / "weights" / "best.pt"
    if not origem.is_file():
        raise PromocaoInvalida(f"best.pt nao encontrado em {origem}")

    ultima = sessao.scalar(select(func.max(Modelo.versao)).where(Modelo.projeto_id == projeto.id))
    versao = (ultima or 0) + 1

    destino = pasta_projeto(empresa_slug, projeto.slug) / "models" / f"v{versao}.pt"
    destino.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(origem, destino)

    modelo = Modelo(
        projeto_id=projeto.id,
        treino_id=treino.id,
        versao=versao,
        nome=nome or f"v{versao} · {treino.nome}",
        arquivo=relativo(destino),
        tamanho_bytes=destino.stat().st_size,
        sha256=_sha256_arquivo(destino),
        nomes_json={str(c.class_id): c.nome for c in projeto.classes},
        framework_versao=str(treino.versoes_json.get("ultralytics", "")),
        metricas_json={
            **treino.metricas_json,
            "melhor_epoca": treino.melhor_epoca,
            "dataset_id": treino.dataset_id,
        },
        origem=OrigemModelo.treino,
    )
    sessao.add(modelo)
    sessao.flush()
    return modelo


def ativar(
    sessao: Session,
    projeto: Projeto,
    modelo: Modelo,
    *,
    usuario_id: int | None = None,
    motivo: str | None = None,
) -> Implantacao:
    """Troca o modelo ativo do projeto e fecha a implantacao anterior (§7, inv. 3)."""
    if modelo.projeto_id != projeto.id:
        raise PromocaoInvalida("o modelo e de outro projeto")
    if modelo.oculto:
        raise PromocaoInvalida(f"o modelo '{modelo.nome}' esta oculto; reexiba antes de ativar")

    agora = datetime.now(UTC)
    anterior_id = projeto.modelo_ativo_id

    if anterior_id == modelo.id:
        raise PromocaoInvalida(f"o modelo '{modelo.nome}' ja e o ativo")

    _fechar_implantacao_aberta(sessao, projeto, agora)

    implantacao = Implantacao(
        projeto_id=projeto.id,
        modelo_id=modelo.id,
        modelo_anterior_id=anterior_id,
        usuario_id=usuario_id,
        motivo=motivo,
        inicio=agora,
    )
    sessao.add(implantacao)
    projeto.modelo_ativo_id = modelo.id
    sessao.flush()
    return implantacao


def _fechar_implantacao_aberta(sessao: Session, projeto: Projeto, quando: datetime) -> None:
    aberta = sessao.scalars(
        select(Implantacao).where(Implantacao.projeto_id == projeto.id, Implantacao.fim.is_(None))
    ).first()
    if aberta is not None:
        aberta.fim = quando


def ocultar(sessao: Session, projeto: Projeto, modelo: Modelo) -> None:
    """Tira o modelo das listas sem apagar nada.

    Apagar de verdade quebraria o que cita o modelo: inspecoes passadas, o
    historico de implantacao e as avaliacoes - e o sha256 que a monografia usa
    como prova. Se ele for o ativo, o projeto fica sem modelo ativo e a
    implantacao e fechada, para o historico mostrar ate quando ele valeu.
    """
    if modelo.projeto_id != projeto.id:
        raise PromocaoInvalida("o modelo e de outro projeto")
    if modelo.oculto:
        return

    if projeto.modelo_ativo_id == modelo.id:
        _fechar_implantacao_aberta(sessao, projeto, datetime.now(UTC))
        projeto.modelo_ativo_id = None

    modelo.oculto = True
    sessao.flush()


def reexibir(sessao: Session, projeto: Projeto, modelo: Modelo) -> None:
    """Volta o modelo para as listas. Nao reativa: ativar continua explicito."""
    if modelo.projeto_id != projeto.id:
        raise PromocaoInvalida("o modelo e de outro projeto")
    modelo.oculto = False
    sessao.flush()


def detectar_contaminacao(
    sessao: Session, modelo: Modelo, dataset: Dataset, particao: str
) -> tuple[bool, list[str]]:
    """§7, invariante 4. Devolve (contaminado, motivos em pt-BR).

    Duas fontes de contaminacao:
    1. modelo importado - nao ha split registrado, entao nao da para afirmar que
       ele nao viu essas imagens;
    2. intersecao de sha256 entre a particao avaliada agora e o que o modelo viu
       no treino. Compara CONTEUDO, nao id: a mesma foto reimportada em outro
       projeto teria id diferente e passaria batido.
    """
    motivos: list[str] = []

    if modelo.origem is OrigemModelo.importado or modelo.treino_id is None:
        motivos.append(
            "Modelo importado, sem split registrado: nao e possivel afirmar que "
            "estas imagens ficaram fora do treino."
        )
        return True, motivos

    treino = sessao.get(Treino, modelo.treino_id)
    if treino is None or treino.dataset_id is None:
        motivos.append("O treino de origem nao registrou dataset.")
        return True, motivos

    avaliadas = set(
        sessao.scalars(
            select(Imagem.sha256)
            .join(DatasetImagem, DatasetImagem.imagem_id == Imagem.id)
            .where(
                DatasetImagem.dataset_id == dataset.id,
                DatasetImagem.particao == particao,
            )
        ).all()
    )
    treinadas = set(
        sessao.scalars(
            select(Imagem.sha256)
            .join(DatasetImagem, DatasetImagem.imagem_id == Imagem.id)
            .where(
                DatasetImagem.dataset_id == treino.dataset_id,
                DatasetImagem.particao == "train",
            )
        ).all()
    )

    intersecao = avaliadas & treinadas
    if intersecao:
        motivos.append(
            f"{len(intersecao)} das {len(avaliadas)} imagens desta particao "
            "estavam no treino deste modelo: as metricas superestimam o desempenho."
        )
        return True, motivos

    if dataset.limitacoes_json:
        motivos.extend(dataset.limitacoes_json)

    return False, motivos


def caminho_pesos(modelo: Modelo) -> Path:
    return absoluto(modelo.arquivo)


def indices_de_defeito(projeto: Projeto) -> list[int]:
    """`class_id` das classes marcadas como defeito - alimenta a `conf_sugerida`."""
    return [c.class_id for c in projeto.classes if c.eh_defeito]
