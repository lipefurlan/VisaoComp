"""Divisao treino/validacao/teste (§6.4).

Duas estrategias, e a diferenca entre elas e a diferenca entre um numero honesto
e um numero contaminado:

- `aleatorio` embaralha imagens. E o `train_val_split.py` do video. Quando as
  fotos vem da mesma sessao - mesma peca, mesma luz, mesmo angulo, segundos de
  diferenca - a validacao acaba cheia de quase-copias do treino, e o mAP sobe
  sem o modelo ter aprendido nada que generalize.
- `por_sessao` mantem cada sessao inteira de um lado so. O numero cai, e e esse
  numero que vale, porque na linha a peca nova nunca veio da mesma sessao.

Tudo aqui e funcao pura sobre dataclasses: nao toca banco nem disco, e por isso
da para testar as regras de verdade (§17, `test_split.py`).
"""

from __future__ import annotations

import enum
import random
from collections import Counter, defaultdict
from dataclasses import dataclass, field

TENTATIVAS_SEED = 200


class Particao(enum.StrEnum):
    train = "train"
    val = "val"
    test = "test"


class SplitImpossivel(Exception):
    """A divisao pedida nao existe com os dados atuais."""


@dataclass(frozen=True)
class ImagemParaSplit:
    id: int
    sessao_id: int
    #  (dia, camera, local): duas sessoes com a mesma chave sao provavelmente a
    #  mesma cena, e nao contam como sessoes distintas para o gate (§6.2).
    chave_cena: tuple
    classes: tuple[int, ...]
    sem_rotulo: bool = False
    sem_objetos: bool = False


@dataclass
class Resultado:
    particoes: dict[int, Particao] = field(default_factory=dict)
    sessoes_val: list[int] = field(default_factory=list)
    sessoes_teste: list[int] = field(default_factory=list)
    seed_usada: int | None = None
    limitacoes: list[str] = field(default_factory=list)

    def ids(self, particao: Particao) -> list[int]:
        return sorted(i for i, p in self.particoes.items() if p is particao)

    def contagem(self) -> dict[str, int]:
        contas = Counter(p.value for p in self.particoes.values())
        return {p.value: contas.get(p.value, 0) for p in Particao}


def elegiveis(
    imagens: list[ImagemParaSplit], *, incluir_sem_rotulo: bool = False
) -> list[ImagemParaSplit]:
    """Filtra o que pode entrar num dataset (§6.4).

    `sem_rotulo` e ausencia de informacao: entra so quando pedido explicitamente,
    porque tratar "nao rotulei ainda" como "nao tem objeto" ensina o modelo a nao
    detectar. `sem_objetos` e o oposto - alguem olhou e disse que nao ha objeto -
    e por isso entra sempre.
    """
    return [i for i in imagens if incluir_sem_rotulo or not i.sem_rotulo]


def _classes_presentes(imagens: list[ImagemParaSplit]) -> set[int]:
    return {c for i in imagens for c in i.classes}


def contar_sessoes_distintas(imagens: list[ImagemParaSplit]) -> int:
    """Conta CENAS, nao ids de sessao: 4 blocos do mesmo minuto sao 1 cena."""
    return len({i.chave_cena for i in imagens})


def dividir_aleatorio(
    imagens: list[ImagemParaSplit], *, proporcao_treino: float = 0.9, seed: int = 0
) -> Resultado:
    """Embaralha por imagem. Deterministico dada a seed - reproduzivel na monografia."""
    if not imagens:
        raise SplitImpossivel("nenhuma imagem elegivel para o dataset")

    ordenadas = sorted(imagens, key=lambda i: i.id)
    embaralhadas = ordenadas[:]
    random.Random(seed).shuffle(embaralhadas)

    corte = max(1, round(len(embaralhadas) * proporcao_treino))
    corte = min(corte, len(embaralhadas) - 1) if len(embaralhadas) > 1 else corte

    resultado = Resultado(seed_usada=seed)
    for indice, imagem in enumerate(embaralhadas):
        resultado.particoes[imagem.id] = Particao.train if indice < corte else Particao.val

    if contar_sessoes_distintas(imagens) < 2:
        resultado.limitacoes.append(
            "Split aleatorio sobre uma unica cena: as imagens de validacao sao "
            "quase-copias das de treino, entao as metricas superestimam o "
            "desempenho em pecas novas."
        )
    else:
        resultado.limitacoes.append(
            "Split aleatorio: imagens da mesma sessao caem nos dois lados, o que "
            "infla as metricas. Prefira o split por sessao quando houver mais de "
            "uma cena."
        )
    return resultado


def dividir_por_sessao(
    imagens: list[ImagemParaSplit],
    *,
    proporcao_treino: float = 0.8,
    sessoes_val: list[int] | None = None,
    sessoes_teste: list[int] | None = None,
    seed: int = 0,
) -> Resultado:
    """Mantem cada sessao inteira de um lado so (anti-vazamento).

    Com `sessoes_val`/`sessoes_teste` a alocacao e manual - e assim que o dataset
    v2 congela a sessao celular-D como teste. Sem elas, aloca gulosamente da
    maior para a menor ate atingir a fracao de treino, tentando ate 200 seeds
    para que toda classe apareca na validacao (um mAP por classe sem instancia
    na validacao nao significa nada).
    """
    if not imagens:
        raise SplitImpossivel("nenhuma imagem elegivel para o dataset")

    distintas = contar_sessoes_distintas(imagens)
    if distintas < 2:
        raise SplitImpossivel(
            "apenas 1 sessao de captura distinta; nao da para separar treino de "
            "validacao sem vazamento. Capture uma segunda sessao (outro dia, "
            "outra luz ou outra camera) ou use o split aleatorio e registre a "
            "limitacao."
        )

    por_sessao: dict[int, list[ImagemParaSplit]] = defaultdict(list)
    for imagem in imagens:
        por_sessao[imagem.sessao_id].append(imagem)

    fixas_val = set(sessoes_val or [])
    fixas_teste = set(sessoes_teste or [])
    desconhecidas = (fixas_val | fixas_teste) - por_sessao.keys()
    if desconhecidas:
        raise SplitImpossivel(
            f"sessoes {sorted(desconhecidas)} nao tem imagens elegiveis neste projeto"
        )
    if fixas_val & fixas_teste:
        raise SplitImpossivel("a mesma sessao nao pode ser validacao e teste")

    livres = [s for s in por_sessao if s not in fixas_val and s not in fixas_teste]
    todas_as_classes = _classes_presentes(imagens)

    melhor: Resultado | None = None
    for tentativa in range(TENTATIVAS_SEED):
        atual = _alocar(
            por_sessao,
            livres,
            fixas_val,
            fixas_teste,
            proporcao_treino=proporcao_treino,
            seed=seed + tentativa,
        )
        if atual is None:
            continue
        melhor = melhor or atual
        na_validacao = _classes_presentes([i for s in atual.sessoes_val for i in por_sessao[s]])
        if todas_as_classes <= na_validacao:
            atual.seed_usada = seed + tentativa
            return _com_limitacoes(atual, por_sessao, todas_as_classes)

    if melhor is None:
        raise SplitImpossivel(
            "nao foi possivel separar sessoes mantendo treino e validacao nao vazios"
        )

    melhor.limitacoes.append(
        "Nenhuma combinacao de sessoes coloca todas as classes na validacao. "
        "O mAP das classes ausentes nao e mensuravel neste dataset."
    )
    return _com_limitacoes(melhor, por_sessao, todas_as_classes)


def _alocar(
    por_sessao: dict[int, list[ImagemParaSplit]],
    livres: list[int],
    fixas_val: set[int],
    fixas_teste: set[int],
    *,
    proporcao_treino: float,
    seed: int,
) -> Resultado | None:
    """Alocacao gulosa: maiores sessoes primeiro para o treino."""
    resultado = Resultado()
    resultado.sessoes_teste = sorted(fixas_teste)

    if fixas_val:
        # Escolha explicita do usuario: a validacao e exatamente o que ele fixou,
        # e todo o resto vai para treino. Empurrar mais sessoes para a validacao
        # aqui contrariaria o que ele pediu.
        treino = list(livres)
        validacao = sorted(fixas_val)
    else:
        alvo_treino = sum(len(por_sessao[s]) for s in livres) * proporcao_treino
        ordenadas = sorted(livres, key=lambda s: (-len(por_sessao[s]), s))
        if seed:
            # Desempata sessoes de tamanho parecido sem perder o "maiores primeiro".
            random.Random(seed).shuffle(ordenadas)
            ordenadas.sort(key=lambda s: -len(por_sessao[s]))

        treino, validacao = [], []
        acumulado = 0
        for sessao in ordenadas:
            tamanho = len(por_sessao[sessao])
            if acumulado + tamanho <= alvo_treino or not treino:
                treino.append(sessao)
                acumulado += tamanho
            else:
                validacao.append(sessao)

    if not treino or not validacao:
        return None

    resultado.sessoes_val = sorted(set(validacao))
    for sessao in treino:
        for imagem in por_sessao[sessao]:
            resultado.particoes[imagem.id] = Particao.train
    for sessao in resultado.sessoes_val:
        for imagem in por_sessao[sessao]:
            resultado.particoes[imagem.id] = Particao.val
    for sessao in resultado.sessoes_teste:
        for imagem in por_sessao[sessao]:
            resultado.particoes[imagem.id] = Particao.test
    return resultado


def _com_limitacoes(
    resultado: Resultado,
    por_sessao: dict[int, list[ImagemParaSplit]],
    todas_as_classes: set[int],
) -> Resultado:
    """Texto pronto em pt-BR para a secao de limitacoes da monografia (§6.4)."""
    imagens_val = [i for s in resultado.sessoes_val for i in por_sessao[s]]

    if not resultado.sessoes_teste:
        resultado.limitacoes.append(
            "Sem particao de teste independente: as metricas vem da validacao, "
            "que participou da escolha do melhor epoch."
        )
    if len(imagens_val) < 30:
        resultado.limitacoes.append(
            f"Validacao com {len(imagens_val)} imagens (< 30): a variancia das "
            "metricas e alta e a comparacao entre modelos fica fragil."
        )

    cenas = {i.chave_cena for s in resultado.sessoes_val for i in por_sessao[s]}
    cenas_treino = {
        i.chave_cena
        for s, imagens in por_sessao.items()
        if s not in resultado.sessoes_val and s not in resultado.sessoes_teste
        for i in imagens
    }
    if cenas & cenas_treino:
        resultado.limitacoes.append(
            "Sessoes de treino e de validacao compartilham dia, camera e local: "
            "provavelmente sao a mesma cena, e a separacao por sessao nao esta "
            "evitando o vazamento."
        )

    faltando = todas_as_classes - _classes_presentes(imagens_val)
    if faltando:
        resultado.limitacoes.append(
            f"{len(faltando)} classe(s) sem nenhuma instancia na validacao."
        )
    return resultado
