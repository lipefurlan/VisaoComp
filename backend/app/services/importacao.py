"""Importacao de export YOLO / Label Studio (§6.2).

Aceita a arvore plana (`images/ labels/ classes.txt`) e a ja dividida
(`train/ validation/ test`, cada uma com `images/` e `labels/`). A divisao de
origem e DESCARTADA de proposito: quem decide particao aqui e o modulo de
datasets (§6.4), a partir de sessoes - herdar o split aleatorio de outra
ferramenta e exatamente como um mAP contaminado entra sem ninguem ver.

Classes sao mapeadas por NOME, nunca por ordem. Mapear por indice e o jeito
classico de trocar rotulo em silencio: o modelo treina invertido e isso so
aparece como "ficou ruim" tres fases depois.
"""

from __future__ import annotations

import zipfile
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from unicodedata import combining, normalize

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.storage import relativo
from app.models.classe import PALETA_PADRAO, Classe
from app.models.imagem import Anotacao, Imagem, OrigemAnotacao, StatusImagem
from app.models.projeto import Projeto
from app.models.sessao import OrigemSessao, SessaoCaptura
from app.services import yolo
from app.services.imagens import EXTENSOES_ACEITAS, ImagemInvalida, ImagemProcessada, processar
from app.services.sessoes import inferir_blocos

MAX_ENTRADAS_ZIP = 5_000
MAX_DESCOMPRIMIDO = 2 * 1024**3  # 2 GB
RAZAO_MAX_COMPRESSAO = 200  # defesa contra zip bomb


class ImportacaoInvalida(Exception):
    pass


class ClassesDivergentes(ImportacaoInvalida):
    """O projeto ja tem classes e o export traz nomes que nao existem nelas."""

    def __init__(self, faltantes: list[str], existentes: list[str]) -> None:
        self.faltantes = faltantes
        self.existentes = existentes
        super().__init__(
            "O export usa classes que o projeto nao tem: "
            + ", ".join(faltantes)
            + ". Classes do projeto: "
            + (", ".join(existentes) or "(nenhuma)")
        )


@dataclass
class Relatorio:
    importadas: int = 0
    duplicadas: int = 0
    sem_rotulo: int = 0
    caixas: int = 0
    caixas_por_classe: dict[str, int] = field(default_factory=dict)
    sessoes_criadas: list[str] = field(default_factory=list)
    classes_criadas: list[str] = field(default_factory=list)
    txt_invalidos: list[str] = field(default_factory=list)
    ilegiveis: list[str] = field(default_factory=list)


def _chave(nome: str) -> str:
    """Nome de classe comparavel: sem acento, sem caixa, sem espaco duplicado."""
    sem_acento = "".join(c for c in normalize("NFD", nome) if not combining(c))
    return " ".join(sem_acento.lower().split())


def _localizar_pares(raiz: Path) -> tuple[list[Path], dict[str, Path]]:
    """Devolve (imagens, rotulos por nome-base), varrendo arvore plana ou dividida."""
    imagens = [
        p
        for p in raiz.rglob("*")
        if p.is_file()
        and p.suffix.lower() in EXTENSOES_ACEITAS
        and "images" in {parte.lower() for parte in p.parts}
    ]
    if not imagens:
        # Export sem a pasta `images/`: aceita qualquer imagem sob a raiz.
        imagens = [
            p for p in raiz.rglob("*") if p.is_file() and p.suffix.lower() in EXTENSOES_ACEITAS
        ]

    rotulos = {
        p.stem: p
        for p in raiz.rglob("*.txt")
        if p.is_file() and p.name not in {"classes.txt", "notes.txt"}
    }
    return sorted(imagens), rotulos


def _classes_do_export(raiz: Path, *, ha_rotulos: bool) -> list[str]:
    """Nomes do `classes.txt`, ou lista vazia numa pasta de fotos sem rotulo.

    Uma pasta so com fotos e um caso legitimo - e como as 112 fotos brutas de
    `Fotos_Tubos_2` entram, para demonstrar o passo de rotulagem. So e erro
    quando ha `.txt` de rotulo sem o `classes.txt` que da sentido aos indices.
    """
    arquivo = next((p for p in raiz.rglob("classes.txt") if p.is_file()), None)
    if arquivo is None:
        if ha_rotulos:
            raise ImportacaoInvalida(
                "o export tem rotulos .txt mas nao tem classes.txt - sem ele os "
                "indices das caixas nao significam nada"
            )
        return []
    nomes = yolo.ler_classes_txt(arquivo)
    if not nomes:
        raise ImportacaoInvalida("classes.txt esta vazio")
    return nomes


def _resolver_classes(
    sessao_bd: Session, projeto: Projeto, nomes_export: list[str], relatorio: Relatorio
) -> dict[int, Classe]:
    """`class_id` do export -> Classe do projeto, mapeado por nome.

    Projeto sem classes: cria na ordem do `classes.txt`, preservando o `class_id`
    (a invariante do §6.1 exige que o indice do txt continue valendo).
    """
    existentes = {_chave(c.nome): c for c in projeto.classes}

    if not existentes:
        criadas: dict[int, Classe] = {}
        for indice, nome in enumerate(nomes_export):
            classe = Classe(
                projeto_id=projeto.id,
                class_id=indice,
                nome=nome,
                cor=PALETA_PADRAO[indice % len(PALETA_PADRAO)],
                # Heuristica so para nao deixar o campo vazio; a tela de classes
                # e onde o usuario confirma o que e defeito.
                eh_defeito="defeito" in _chave(nome),
                ordem=indice,
            )
            sessao_bd.add(classe)
            criadas[indice] = classe
            relatorio.classes_criadas.append(nome)
        sessao_bd.flush()
        return criadas

    faltantes = [n for n in nomes_export if _chave(n) not in existentes]
    if faltantes:
        raise ClassesDivergentes(faltantes, [c.nome for c in projeto.classes])
    return {indice: existentes[_chave(n)] for indice, n in enumerate(nomes_export)}


def extrair_zip(caminho_zip: Path, destino: Path) -> Path:
    """Extrai com protecao contra path traversal e zip bomb (§16)."""
    with zipfile.ZipFile(caminho_zip) as arquivo:
        entradas = arquivo.infolist()
        if len(entradas) > MAX_ENTRADAS_ZIP:
            raise ImportacaoInvalida(
                f"ZIP com {len(entradas)} entradas (limite {MAX_ENTRADAS_ZIP})"
            )

        total = sum(e.file_size for e in entradas)
        comprimido = sum(e.compress_size for e in entradas) or 1
        if total > MAX_DESCOMPRIMIDO:
            raise ImportacaoInvalida("ZIP descomprimido passa de 2 GB")
        if total / comprimido > RAZAO_MAX_COMPRESSAO:
            raise ImportacaoInvalida("razao de compressao suspeita (possivel zip bomb)")

        destino.mkdir(parents=True, exist_ok=True)
        alvo = destino.resolve()
        for entrada in entradas:
            if entrada.is_dir():
                continue
            saida = (destino / entrada.filename).resolve()
            if not str(saida).startswith(str(alvo)):
                raise ImportacaoInvalida(
                    f"entrada com caminho para fora do ZIP: {entrada.filename}"
                )
            saida.parent.mkdir(parents=True, exist_ok=True)
            with arquivo.open(entrada) as origem, saida.open("wb") as gravando:
                gravando.write(origem.read())
    return destino


def _nova_sessao(
    sessao_bd: Session,
    projeto: Projeto,
    nome: str,
    quando: datetime | None,
    relatorio: Relatorio,
) -> SessaoCaptura:
    sessao = SessaoCaptura(
        projeto_id=projeto.id,
        nome=nome,
        origem=OrigemSessao.import_,
        capturado_em=quando,
    )
    sessao_bd.add(sessao)
    sessao_bd.flush()
    relatorio.sessoes_criadas.append(nome)
    return sessao


def importar_pasta(
    sessao_bd: Session,
    projeto: Projeto,
    raiz: Path,
    *,
    pasta_projeto: Path,
    nome_sessao_unica: str | None = None,
) -> Relatorio:
    """Importa um export YOLO ja extraido em `raiz`.

    Com `nome_sessao_unica`, tudo cai numa sessao so; sem ele, as sessoes sao
    inferidas pelo carimbo de tempo do nome do arquivo (gap > 3 min).
    """
    relatorio = Relatorio()

    imagens, rotulos = _localizar_pares(raiz)
    if not imagens:
        raise ImportacaoInvalida("nenhuma imagem encontrada no export")

    nomes_export = _classes_do_export(raiz, ha_rotulos=bool(rotulos))
    por_class_id = (
        _resolver_classes(sessao_bd, projeto, nomes_export, relatorio) if nomes_export else {}
    )
    nc = len(nomes_export)

    ja_no_projeto = set(
        sessao_bd.scalars(select(Imagem.sha256).where(Imagem.projeto_id == projeto.id)).all()
    )

    # 1) Processa os arquivos primeiro, para so entao agrupar por tempo real.
    processadas: list[tuple[Path, ImagemProcessada]] = []
    for caminho in imagens:
        try:
            resultado = processar(
                caminho.read_bytes(),
                caminho.name,
                pasta_projeto=pasta_projeto,
                guardar_original=projeto.guardar_original,
            )
        except (ImagemInvalida, OSError) as exc:
            relatorio.ilegiveis.append(f"{caminho.name}: {exc}")
            continue

        if resultado.sha256 in ja_no_projeto:
            relatorio.duplicadas += 1
            continue
        ja_no_projeto.add(resultado.sha256)
        processadas.append((caminho, resultado))

    # 2) Sessoes: blocos por gap, mais um balde para o que nao tem carimbo.
    sessoes_por_arquivo: dict[str, SessaoCaptura] = {}
    if nome_sessao_unica:
        unica = _nova_sessao(sessao_bd, projeto, nome_sessao_unica, None, relatorio)
        sessoes_por_arquivo = {caminho.name: unica for caminho, _ in processadas}
    else:
        com_data = [(c.name, r.capturado_em) for c, r in processadas if r.capturado_em]
        for bloco in inferir_blocos(com_data):
            sessao = _nova_sessao(sessao_bd, projeto, bloco.nome, bloco.inicio, relatorio)
            for arquivo in bloco.arquivos:
                sessoes_por_arquivo[arquivo] = sessao

        sem_data = [c.name for c, r in processadas if not r.capturado_em]
        if sem_data:
            sessao = _nova_sessao(sessao_bd, projeto, "sem data no arquivo", None, relatorio)
            for arquivo in sem_data:
                sessoes_por_arquivo[arquivo] = sessao

    # 3) Grava imagens e caixas.
    for caminho, resultado in processadas:
        rotulo = rotulos.get(caminho.stem)
        caixas: list[yolo.Caixa] = []
        status = StatusImagem.sem_rotulo
        sem_objetos = False

        if rotulo is not None:
            try:
                caixas = yolo.ler_caixas(rotulo.read_text(encoding="utf-8"), nc=nc)
            except (yolo.RotuloInvalido, OSError) as exc:
                # A imagem inteira e pulada: importar a foto sem o rotulo dela
                # seria pior, viraria um negativo falso no treino.
                relatorio.txt_invalidos.append(f"{rotulo.name}: {exc}")
                continue
            status = StatusImagem.revisada
            sem_objetos = not caixas

        imagem = Imagem(
            projeto_id=projeto.id,
            sessao_id=sessoes_por_arquivo[caminho.name].id,
            arquivo=relativo(resultado.caminho_trabalho),
            arquivo_original=(
                relativo(resultado.caminho_original) if resultado.caminho_original else None
            ),
            thumb=relativo(resultado.caminho_thumb),
            largura=resultado.largura,
            altura=resultado.altura,
            sha256=resultado.sha256,
            nome_original=resultado.nome_original,
            status=status,
            sem_objetos=sem_objetos,
            capturado_em=resultado.capturado_em,
        )
        sessao_bd.add(imagem)
        sessao_bd.flush()

        for caixa in caixas:
            classe = por_class_id[caixa.class_id]
            sessao_bd.add(
                Anotacao(
                    imagem_id=imagem.id,
                    classe_id=classe.id,
                    xc=caixa.xc,
                    yc=caixa.yc,
                    w=caixa.w,
                    h=caixa.h,
                    origem=OrigemAnotacao.import_,
                )
            )
            relatorio.caixas += 1
            relatorio.caixas_por_classe[classe.nome] = (
                relatorio.caixas_por_classe.get(classe.nome, 0) + 1
            )

        relatorio.importadas += 1
        if status is StatusImagem.sem_rotulo:
            relatorio.sem_rotulo += 1

    return relatorio
