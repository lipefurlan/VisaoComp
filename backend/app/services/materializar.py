"""Materializacao congelada de um dataset versionado (§6.4).

Por que copiar em vez de guardar so a lista de imagens: a versao 1 do plano
usava listas apontando para `images/` do projeto, e o Ultralytics resolvia
`labels/` ao lado. O efeito era que editar uma caixa DEPOIS de criar o dataset v1
mudava silenciosamente o que o treino v1 tinha visto - e o run ficava
irreproduzivel sem ninguem perceber.

Agora:
- `images/<particao>/*.jpg` sao hardlinks NTFS (`os.link`): mesmo inode, nao
  duplica os ~400 MB, e nao precisa de admin. Se falhar (volume diferente,
  sistema de arquivos sem suporte), cai para copia.
- `labels/<particao>/*.txt` sao COPIA de verdade, escrita agora. Rotulo e o que
  muda com o tempo; imagem e imutavel por sha256.
- `hash_conteudo` fecha o conjunto: o `POST /treinos` recalcula e recusa treinar
  se a pasta divergir do que foi registrado.
"""

from __future__ import annotations

import hashlib
import os
import shutil
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from app.services.split import Particao


@dataclass(frozen=True)
class ItemDataset:
    """Uma imagem ja resolvida para materializacao."""

    imagem_id: int
    particao: Particao
    caminho_imagem: Path
    sha256: str
    nome_arquivo: str
    conteudo_label: str


@dataclass
class Materializacao:
    pasta: Path
    data_yaml: Path
    hash_conteudo: str
    hardlinks: int = 0
    copias: int = 0
    por_particao: dict[str, int] = field(default_factory=dict)


def _ligar_ou_copiar(origem: Path, destino: Path) -> bool:
    """Devolve True se criou hardlink, False se teve de copiar."""
    if destino.exists():
        destino.unlink()
    try:
        os.link(origem, destino)
        return True
    except (OSError, NotImplementedError):
        # Volume diferente, FAT32, ou permissao: copia resolve, so ocupa espaco.
        shutil.copy2(origem, destino)
        return False


def calcular_hash(itens: list[ItemDataset]) -> str:
    """sha256 da concatenacao ordenada de (particao, nome, sha da imagem, rotulo).

    Ordenado para nao depender da ordem de leitura do banco nem do disco; inclui
    o conteudo do rotulo porque um dataset com as mesmas imagens e caixas
    diferentes e outro dataset.
    """
    resumo = hashlib.sha256()
    for item in sorted(itens, key=lambda i: (i.particao.value, i.nome_arquivo)):
        resumo.update(item.particao.value.encode())
        resumo.update(item.nome_arquivo.encode())
        resumo.update(item.sha256.encode())
        resumo.update(item.conteudo_label.encode())
    return resumo.hexdigest()


def materializar(
    itens: list[ItemDataset],
    *,
    destino: Path,
    nomes_classes: dict[int, str],
) -> Materializacao:
    """Escreve a arvore do dataset e o `data.yaml`, e devolve o hash do conjunto."""
    if not itens:
        raise ValueError("dataset sem imagens")

    if destino.exists():
        shutil.rmtree(destino)

    particoes_usadas = {i.particao for i in itens}
    for particao in particoes_usadas:
        (destino / "images" / particao.value).mkdir(parents=True, exist_ok=True)
        (destino / "labels" / particao.value).mkdir(parents=True, exist_ok=True)

    resultado = Materializacao(
        pasta=destino, data_yaml=destino / "data.yaml", hash_conteudo=calcular_hash(itens)
    )

    for item in itens:
        base = item.nome_arquivo
        alvo_imagem = destino / "images" / item.particao.value / base
        if _ligar_ou_copiar(item.caminho_imagem, alvo_imagem):
            resultado.hardlinks += 1
        else:
            resultado.copias += 1

        alvo_label = destino / "labels" / item.particao.value / f"{Path(base).stem}.txt"
        alvo_label.write_text(item.conteudo_label, encoding="utf-8")

        chave = item.particao.value
        resultado.por_particao[chave] = resultado.por_particao.get(chave, 0) + 1

    _escrever_data_yaml(resultado.data_yaml, destino, particoes_usadas, nomes_classes)
    return resultado


def _escrever_data_yaml(
    caminho: Path,
    raiz: Path,
    particoes: set[Particao],
    nomes_classes: dict[int, str],
) -> None:
    """`path` absoluto e `names` como dict: o formato que o Ultralytics 8.3 espera."""
    dados: dict[str, object] = {
        "path": str(raiz).replace("\\", "/"),
        "train": f"images/{Particao.train.value}",
        "val": f"images/{Particao.val.value}",
    }
    if Particao.test in particoes:
        dados["test"] = f"images/{Particao.test.value}"
    dados["nc"] = len(nomes_classes)
    dados["names"] = {int(k): v for k, v in sorted(nomes_classes.items())}

    caminho.write_text(
        yaml.safe_dump(dados, allow_unicode=True, sort_keys=False),
        encoding="utf-8",
    )


def conferir_hash(itens: list[ItemDataset], esperado: str) -> bool:
    """Defesa em profundidade do §6.4: o `POST /treinos` recusa se divergir."""
    return calcular_hash(itens) == esperado
