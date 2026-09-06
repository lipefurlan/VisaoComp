"""Upload de fotos pelo navegador (§6.2).

Por que isto faltava. O §6.2 lista upload em lote como M1, mas o unico caminho
de ingestao que existia era `POST /imagens/importar`, que recebe um CAMINHO DE
PASTA no servidor. Isso funciona para quem esta sentado na maquina; nao funciona
para a equipe de captura, que chega com o cartao da camera na mao e precisa
mandar as fotos pela tela.

O ZIP entra pelo mesmo endpoint: um cartao com 50 fotos vira um arquivo so.

Seguranca (§16): nome de arquivo NUNCA vira caminho. O disco e enderecado pelo
sha256 do conteudo, e o nome original fica so como texto no banco - entao
`..\\..\\app.db` como nome de arquivo e apenas um nome feio numa coluna.
"""

from __future__ import annotations

import shutil
import tempfile
import zipfile
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.projetos import _do_usuario
from app.core.rbac import exigir_perfis
from app.core.storage import pasta_projeto, relativo
from app.db import obter_sessao
from app.models.imagem import Imagem, StatusImagem
from app.models.sessao import OrigemSessao, SessaoCaptura
from app.models.usuario import Usuario
from app.schemas.projetos import RelatorioImportacao
from app.services import imagens as servico
from app.services.imagens import EXTENSOES_ACEITAS, ImagemInvalida

roteador = APIRouter(prefix="/projetos/{projeto_id}/imagens", tags=["imagens"])

# 60 fotos de celular a 12 MP cabem folgadas; acima disso e engano do usuario.
MAX_ARQUIVOS = 300
MAX_BYTES_ARQUIVO = 30 * 1024 * 1024
MAX_BYTES_ZIP = 500 * 1024 * 1024
# Um ZIP de 2 KB que descompacta 10 GB e o ataque classico (§16).
RAZAO_MAX_ZIP = 120


def _sessao_de_destino(
    bd: Session, projeto_id: int, sessao_id: int | None, nova_sessao: str | None
) -> SessaoCaptura:
    """Sessao existente ou nova. Uma das duas, nunca as duas.

    O upload NAO infere sessao por horario como a importacao de pasta faz: quem
    esta na tela sabe de que sessao sao as fotos e escolhe. Inferir aqui criaria
    "sessoes" que a pessoa nao pediu e nao entende.
    """
    if sessao_id is not None:
        alvo = bd.get(SessaoCaptura, sessao_id)
        if alvo is None or alvo.projeto_id != projeto_id:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Sessao de captura nao encontrada")
        return alvo

    nome = (nova_sessao or "").strip()
    if not nome:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            "Escolha uma sessao existente ou de um nome para a nova.",
        )
    criada = SessaoCaptura(projeto_id=projeto_id, nome=nome[:120], origem=OrigemSessao.upload)
    bd.add(criada)
    bd.flush()
    return criada


def _extrair_do_zip(dados: bytes, destino: Path) -> list[tuple[str, bytes]]:
    """Le as imagens de um ZIP com as protecoes do §16."""
    caminho = destino / "envio.zip"
    caminho.write_bytes(dados)
    saida: list[tuple[str, bytes]] = []
    try:
        with zipfile.ZipFile(caminho) as zf:
            total_descompactado = sum(i.file_size for i in zf.infolist())
            if total_descompactado > RAZAO_MAX_ZIP * len(dados):
                raise HTTPException(
                    status.HTTP_400_BAD_REQUEST,
                    "Este ZIP descompacta para um tamanho desproporcional e foi recusado.",
                )
            for item in zf.infolist():
                if item.is_dir():
                    continue
                nome = Path(item.filename).name  # descarta o caminho de dentro do ZIP
                if not nome or not any(nome.lower().endswith(e) for e in EXTENSOES_ACEITAS):
                    continue
                if item.file_size > MAX_BYTES_ARQUIVO:
                    continue
                if len(saida) >= MAX_ARQUIVOS:
                    break
                with zf.open(item) as f:
                    saida.append((nome, f.read()))
    except zipfile.BadZipFile as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Arquivo ZIP invalido") from exc
    return saida


@roteador.post("", response_model=RelatorioImportacao, status_code=status.HTTP_201_CREATED)
async def enviar(
    projeto_id: int,
    arquivos: list[UploadFile] = File(description="Fotos, ou um unico ZIP com elas"),
    sessao_id: int | None = Form(default=None),
    nova_sessao: str | None = Form(default=None),
    bd: Session = Depends(obter_sessao),
    usuario: Usuario = Depends(exigir_perfis("admin", "supervisor")),
) -> RelatorioImportacao:
    projeto = _do_usuario(bd, projeto_id, usuario)
    if len(arquivos) > MAX_ARQUIVOS:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            f"Maximo de {MAX_ARQUIVOS} arquivos por envio. Mande em partes.",
        )

    destino = _sessao_de_destino(bd, projeto.id, sessao_id, nova_sessao)
    pasta = pasta_projeto(usuario.empresa.slug, projeto.slug)

    # sha256 ja gravados: duplicata e ignorada e reportada, nunca duplicada.
    ja_no_projeto = set(
        bd.scalars(select(Imagem.sha256).where(Imagem.projeto_id == projeto.id)).all()
    )

    temporaria = Path(tempfile.mkdtemp(prefix="visaocomp-upload-"))
    try:
        recebidos: list[tuple[str, bytes]] = []
        for enviado in arquivos:
            nome = enviado.filename or "sem-nome"
            dados = await enviado.read(MAX_BYTES_ZIP + 1)
            if nome.lower().endswith(".zip"):
                if len(dados) > MAX_BYTES_ZIP:
                    raise HTTPException(
                        status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, "ZIP acima de 500 MB"
                    )
                recebidos.extend(_extrair_do_zip(dados, temporaria))
            else:
                if len(dados) > MAX_BYTES_ARQUIVO:
                    raise HTTPException(
                        status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                        f"'{nome}' passa de 30 MB",
                    )
                recebidos.append((nome, dados))

        importadas, duplicadas = 0, 0
        ilegiveis: list[str] = []
        for nome, dados in recebidos[:MAX_ARQUIVOS]:
            if not any(nome.lower().endswith(e) for e in EXTENSOES_ACEITAS):
                ilegiveis.append(f"{nome}: extensao nao aceita")
                continue
            try:
                resultado = servico.processar(dados, nome, pasta_projeto=pasta)
            except ImagemInvalida as exc:
                ilegiveis.append(f"{nome}: {exc}")
                continue
            if resultado.sha256 in ja_no_projeto:
                duplicadas += 1
                continue
            ja_no_projeto.add(resultado.sha256)
            bd.add(
                Imagem(
                    projeto_id=projeto.id,
                    sessao_id=destino.id,
                    arquivo=relativo(resultado.caminho_trabalho),
                    arquivo_original=(
                        relativo(resultado.caminho_original)
                        if resultado.caminho_original
                        else None
                    ),
                    thumb=relativo(resultado.caminho_thumb),
                    largura=resultado.largura,
                    altura=resultado.altura,
                    sha256=resultado.sha256,
                    nome_original=resultado.nome_original,
                    status=StatusImagem.sem_rotulo,
                    capturado_em=resultado.capturado_em,
                )
            )
            importadas += 1
        bd.commit()
    finally:
        shutil.rmtree(temporaria, ignore_errors=True)

    return RelatorioImportacao(
        importadas=importadas,
        duplicadas=duplicadas,
        sem_rotulo=importadas,
        caixas=0,
        caixas_por_classe={},
        sessoes_criadas=[destino.nome] if sessao_id is None else [],
        classes_criadas=[],
        txt_invalidos=[],
        ilegiveis=ilegiveis,
    )
