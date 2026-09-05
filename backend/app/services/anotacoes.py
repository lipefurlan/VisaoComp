"""Persistencia de caixas e geracao dos arquivos YOLO do projeto (§6.3).

O banco e a fonte da verdade; `labels/*.txt`, `classes.txt` e `notes.json` sao
DERIVADOS e regenerados a cada alteracao. Isso importa porque o Label Studio, o
Ultralytics e o pacote de implantacao leem os arquivos - se eles e o banco
divergirem, o treino aprende uma coisa e a tela mostra outra.

Os datasets versionados nao usam estes arquivos: eles tem copia propria,
congelada na materializacao (§6.4).
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.storage import absoluto, pasta_projeto
from app.models.classe import Classe
from app.models.imagem import Anotacao, Imagem, OrigemAnotacao, StatusImagem
from app.models.projeto import Projeto
from app.services.yolo import Caixa, escrever_caixas, px_para_normalizado


class AnotacaoInvalida(Exception):
    pass


@dataclass
class CaixaEntrada:
    """Uma caixa vinda da UI: em pixels (editor) ou ja normalizada (import)."""

    classe_id: int
    x1: float
    y1: float
    x2: float
    y2: float
    normalizada: bool = False


def salvar_caixas(
    sessao: Session,
    imagem: Imagem,
    caixas: list[CaixaEntrada],
    *,
    sem_objetos: bool = False,
    origem: OrigemAnotacao = OrigemAnotacao.manual,
) -> Imagem:
    """Substitui TODAS as caixas da imagem e marca como revisada.

    Substituicao total, nao merge: o editor manda o estado completo da tela, e
    um merge deixaria caixas apagadas ressuscitarem.
    """
    if caixas and sem_objetos:
        raise AnotacaoInvalida(
            "'sem objetos' e ter caixas sao coisas opostas: uma imagem nao pode ser as duas"
        )

    validas = {
        c.id
        for c in sessao.scalars(select(Classe).where(Classe.projeto_id == imagem.projeto_id)).all()
    }
    desconhecidas = {c.classe_id for c in caixas} - validas
    if desconhecidas:
        raise AnotacaoInvalida(f"classes {sorted(desconhecidas)} nao sao deste projeto")

    # `.clear()` na colecao, nao `sessao.delete()` uma a uma: com o cascade
    # `delete-orphan`, apagar os objetos por fora deixa a colecao do pai ainda
    # apontando para eles, e o flush tenta anular a FK (`classe_id` NOT NULL).
    imagem.anotacoes.clear()
    sessao.flush()

    for caixa in caixas:
        if caixa.normalizada:
            xc, yc, largura, altura = (
                round((caixa.x1 + caixa.x2) / 2, 6),
                round((caixa.y1 + caixa.y2) / 2, 6),
                round(abs(caixa.x2 - caixa.x1), 6),
                round(abs(caixa.y2 - caixa.y1), 6),
            )
        else:
            xc, yc, largura, altura = px_para_normalizado(
                caixa.x1,
                caixa.y1,
                caixa.x2,
                caixa.y2,
                largura=imagem.largura,
                altura=imagem.altura,
            )
        if largura <= 0 or altura <= 0:
            raise AnotacaoInvalida("caixa com largura ou altura zero")

        # Anexa PELA colecao, nao por `sessao.add()`: senao `imagem.anotacoes`
        # continua vazia em memoria e quem ler logo depois nao ve as caixas novas.
        imagem.anotacoes.append(
            Anotacao(
                classe_id=caixa.classe_id,
                xc=xc,
                yc=yc,
                w=largura,
                h=altura,
                origem=origem,
            )
        )

    imagem.sem_objetos = sem_objetos
    # `revisada` inclui o negativo explicito: alguem olhou e disse que nao ha peca.
    imagem.status = StatusImagem.revisada
    sessao.flush()
    return imagem


def caminho_label(empresa_slug: str, projeto: Projeto, imagem: Imagem) -> Path:
    return pasta_projeto(empresa_slug, projeto.slug) / "labels" / f"{imagem.sha256}.txt"


def regravar_label(sessao: Session, empresa_slug: str, projeto: Projeto, imagem: Imagem) -> Path:
    """Reescreve o `.txt` desta imagem a partir do banco."""
    por_classe = {c.id: c.class_id for c in projeto.classes}
    caixas = [
        Caixa(por_classe[a.classe_id], a.xc, a.yc, a.w, a.h)
        for a in sessao.scalars(select(Anotacao).where(Anotacao.imagem_id == imagem.id)).all()
    ]
    destino = caminho_label(empresa_slug, projeto, imagem)
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(escrever_caixas(caixas), encoding="utf-8")
    return destino


def regravar_classes(empresa_slug: str, projeto: Projeto) -> tuple[Path, Path]:
    """Regenera `classes.txt` e `notes.json` no formato do Label Studio.

    A ordem do `classes.txt` E o `class_id`: e a invariante do §6.1, e e por isso
    que renomear uma classe nao pode reordenar o arquivo.
    """
    pasta = pasta_projeto(empresa_slug, projeto.slug)
    pasta.mkdir(parents=True, exist_ok=True)
    ordenadas = sorted(projeto.classes, key=lambda c: c.class_id)

    arquivo_classes = pasta / "classes.txt"
    arquivo_classes.write_text("".join(f"{c.nome}\n" for c in ordenadas), encoding="utf-8")

    arquivo_notas = pasta / "notes.json"
    arquivo_notas.write_text(
        json.dumps(
            {
                "categories": [{"id": c.class_id, "name": c.nome} for c in ordenadas],
                "info": {"contributor": "VisaoComp", "version": "1.0"},
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    return arquivo_classes, arquivo_notas


def remapear_apos_remocao(sessao: Session, projeto: Projeto, removida: Classe) -> int:
    """Remove uma classe e compacta os `class_id` acima dela.

    Sem a compactacao ficaria um buraco na numeracao, e `nc` no `data.yaml`
    deixaria de bater com o maior indice usado nos `.txt` - o Ultralytics
    aceitaria e treinaria com uma classe fantasma.
    """
    acima = [c for c in projeto.classes if c.class_id > removida.class_id]

    # As caixas da classe saem primeiro: `anotacoes.classe_id` e NOT NULL, e o
    # comportamento padrao do SQLAlchemy ao apagar o pai e tentar anular a FK.
    for anotacao in list(removida.anotacoes):
        sessao.delete(anotacao)
    sessao.flush()

    projeto.classes.remove(removida)
    sessao.flush()
    for classe in sorted(acima, key=lambda c: c.class_id):
        classe.class_id -= 1
    sessao.flush()
    return len(acima)


def regravar_tudo(sessao: Session, empresa_slug: str, projeto: Projeto) -> int:
    """Reescreve todos os `.txt` do projeto. Usado depois de mexer em classes."""
    regravar_classes(empresa_slug, projeto)
    imagens = list(sessao.scalars(select(Imagem).where(Imagem.projeto_id == projeto.id)).all())
    for imagem in imagens:
        regravar_label(sessao, empresa_slug, projeto, imagem)
    return len(imagens)


def caminho_imagem_de_trabalho(imagem: Imagem) -> Path:
    return absoluto(imagem.arquivo)
