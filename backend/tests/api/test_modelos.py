"""Promocao, ativacao e deteccao de contaminacao (§6.7, §7 invariantes 3 e 4)."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from sqlalchemy.orm import Session

from app.models import Modelo, Projeto, StatusTreino, Treino
from app.models.dataset import Dataset, DatasetImagem, ModoSplit
from app.models.dataset import Particao as ParticaoBD
from app.models.imagem import Imagem
from app.models.modelo import OrigemModelo
from app.services import modelos as servico


def _dataset(sessao: Session, projeto: Projeto, versao: int = 1) -> Dataset:
    ds = Dataset(
        projeto_id=projeto.id,
        versao=versao,
        nome=f"v{versao}",
        modo=ModoSplit.por_sessao,
        pasta=f"demo/tubos/datasets/v{versao}",
        data_yaml=f"demo/tubos/datasets/v{versao}/data.yaml",
        hash_conteudo="h" * 64,
    )
    sessao.add(ds)
    sessao.flush()
    return ds


def _ligar(sessao: Session, ds: Dataset, imagens: list[Imagem], particao: str) -> None:
    for imagem in imagens:
        sessao.add(
            DatasetImagem(dataset_id=ds.id, imagem_id=imagem.id, particao=ParticaoBD(particao))
        )
    sessao.flush()


def _modelo(
    sessao: Session, projeto: Projeto, treino: Treino | None, origem=OrigemModelo.treino
) -> Modelo:
    modelo = Modelo(
        projeto_id=projeto.id,
        treino_id=treino.id if treino else None,
        versao=1,
        nome="v1",
        arquivo="demo/tubos/models/v1.pt",
        sha256="m" * 64,
        origem=origem,
    )
    sessao.add(modelo)
    sessao.flush()
    return modelo


@pytest.fixture
def cenario(sessao: Session, empresa):
    """Projeto com 4 imagens: 2 no treino de um dataset, 2 na validacao de outro."""
    projeto = Projeto(empresa_id=empresa.id, nome="Tubos", slug="tubos")
    sessao.add(projeto)
    sessao.flush()

    from app.models.sessao import OrigemSessao, SessaoCaptura

    captura = SessaoCaptura(projeto_id=projeto.id, nome="s1", origem=OrigemSessao.import_)
    sessao.add(captura)
    sessao.flush()

    imagens = []
    for n in range(4):
        img = Imagem(
            projeto_id=projeto.id,
            sessao_id=captura.id,
            arquivo=f"a{n}.jpg",
            thumb=f"t{n}.jpg",
            largura=80,
            altura=60,
            sha256=f"{n}" * 64,
            nome_original=f"a{n}.jpg",
        )
        sessao.add(img)
        imagens.append(img)
    sessao.flush()
    return projeto, imagens


class TestContaminacao:
    def test_particao_disjunta_nao_contamina(self, sessao, cenario):
        projeto, imagens = cenario
        ds = _dataset(sessao, projeto)
        _ligar(sessao, ds, imagens[:2], "train")
        _ligar(sessao, ds, imagens[2:], "val")
        treino = Treino(
            projeto_id=projeto.id,
            dataset_id=ds.id,
            nome="t1",
            status=StatusTreino.concluido,
            pasta="x",
        )
        sessao.add(treino)
        sessao.flush()

        contaminado, motivos = servico.detectar_contaminacao(
            sessao, _modelo(sessao, projeto, treino), ds, "val"
        )

        assert contaminado is False
        assert motivos == []

    def test_imagem_repetida_entre_treino_e_avaliacao_contamina(self, sessao, cenario):
        """O caso que o §7 invariante 4 existe para pegar."""
        projeto, imagens = cenario
        treino_ds = _dataset(sessao, projeto, versao=1)
        _ligar(sessao, treino_ds, imagens[:3], "train")
        treino = Treino(
            projeto_id=projeto.id,
            dataset_id=treino_ds.id,
            nome="t1",
            status=StatusTreino.concluido,
            pasta="x",
        )
        sessao.add(treino)
        sessao.flush()

        # Dataset novo cuja validacao reaproveita uma imagem que o modelo ja viu.
        outro = _dataset(sessao, projeto, versao=2)
        _ligar(sessao, outro, [imagens[0], imagens[3]], "val")

        contaminado, motivos = servico.detectar_contaminacao(
            sessao, _modelo(sessao, projeto, treino), outro, "val"
        )

        assert contaminado is True
        assert "1 das 2 imagens" in motivos[0]

    def test_modelo_importado_e_sempre_contaminado(self, sessao, cenario):
        """Sem split registrado nao da para afirmar que ele nao viu as imagens."""
        projeto, imagens = cenario
        ds = _dataset(sessao, projeto)
        _ligar(sessao, ds, imagens, "val")

        contaminado, motivos = servico.detectar_contaminacao(
            sessao, _modelo(sessao, projeto, None, OrigemModelo.importado), ds, "val"
        )

        assert contaminado is True
        assert "importado" in motivos[0]

    def test_limitacoes_do_dataset_seguem_para_a_avaliacao(self, sessao, cenario):
        """Mesmo limpo de vazamento, o texto de limitacao acompanha o numero."""
        projeto, imagens = cenario
        ds = _dataset(sessao, projeto)
        ds.limitacoes_json = ["Validacao com 11 imagens (< 30): variancia alta."]
        _ligar(sessao, ds, imagens[:2], "train")
        _ligar(sessao, ds, imagens[2:], "val")
        treino = Treino(
            projeto_id=projeto.id,
            dataset_id=ds.id,
            nome="t1",
            status=StatusTreino.concluido,
            pasta="x",
        )
        sessao.add(treino)
        sessao.flush()

        contaminado, motivos = servico.detectar_contaminacao(
            sessao, _modelo(sessao, projeto, treino), ds, "val"
        )

        assert contaminado is False
        assert "variancia alta" in motivos[0]


class TestAtivacao:
    def _dois_modelos(self, sessao, projeto):
        a = _modelo(sessao, projeto, None)
        b = Modelo(
            projeto_id=projeto.id,
            versao=2,
            nome="v2",
            arquivo="demo/tubos/models/v2.pt",
            sha256="n" * 64,
        )
        sessao.add(b)
        sessao.flush()
        return a, b

    def test_ativar_marca_o_projeto(self, sessao, cenario):
        projeto, _ = cenario
        modelo, _ = self._dois_modelos(sessao, projeto)

        servico.ativar(sessao, projeto, modelo, motivo="primeiro")

        assert projeto.modelo_ativo_id == modelo.id

    def test_trocar_fecha_a_implantacao_anterior(self, sessao, cenario):
        """§7 invariante 3: so um ativo, e toda troca deixa rastro."""
        projeto, _ = cenario
        primeiro, segundo = self._dois_modelos(sessao, projeto)
        anterior = servico.ativar(sessao, projeto, primeiro, motivo="v1")

        nova = servico.ativar(sessao, projeto, segundo, motivo="v2 melhor")

        assert anterior.fim is not None
        assert nova.fim is None
        assert nova.modelo_anterior_id == primeiro.id
        assert projeto.modelo_ativo_id == segundo.id

    def test_rollback_e_so_reativar(self, sessao, cenario):
        projeto, _ = cenario
        primeiro, segundo = self._dois_modelos(sessao, projeto)
        servico.ativar(sessao, projeto, primeiro)
        servico.ativar(sessao, projeto, segundo)

        volta = servico.ativar(sessao, projeto, primeiro, motivo="rollback")

        assert projeto.modelo_ativo_id == primeiro.id
        assert volta.modelo_anterior_id == segundo.id

    def test_reativar_o_mesmo_e_erro(self, sessao, cenario):
        projeto, _ = cenario
        modelo, _ = self._dois_modelos(sessao, projeto)
        servico.ativar(sessao, projeto, modelo)

        with pytest.raises(servico.PromocaoInvalida, match="ja e o ativo"):
            servico.ativar(sessao, projeto, modelo)

    def test_modelo_de_outro_projeto_nao_ativa(self, sessao, cenario, empresa):
        projeto, _ = cenario
        outro = Projeto(empresa_id=empresa.id, nome="Outro", slug="outro")
        sessao.add(outro)
        sessao.flush()
        alheio = _modelo(sessao, outro, None)

        with pytest.raises(servico.PromocaoInvalida, match="outro projeto"):
            servico.ativar(sessao, projeto, alheio)


class TestOcultar:
    def _dois(self, sessao, projeto):
        return TestAtivacao()._dois_modelos(sessao, projeto)

    def test_ocultar_nao_apaga_nada(self, sessao, cenario):
        projeto, _ = cenario
        modelo, _ = self._dois(sessao, projeto)

        servico.ocultar(sessao, projeto, modelo)

        assert modelo.oculto is True
        assert sessao.get(Modelo, modelo.id) is not None

    def test_ocultar_o_ativo_deixa_o_projeto_sem_ativo_e_fecha_a_implantacao(self, sessao, cenario):
        projeto, _ = cenario
        modelo, _ = self._dois(sessao, projeto)
        implantacao = servico.ativar(sessao, projeto, modelo)

        servico.ocultar(sessao, projeto, modelo)

        assert projeto.modelo_ativo_id is None
        assert implantacao.fim is not None

    def test_ocultar_outro_nao_mexe_no_ativo(self, sessao, cenario):
        projeto, _ = cenario
        ativo, outro = self._dois(sessao, projeto)
        servico.ativar(sessao, projeto, ativo)

        servico.ocultar(sessao, projeto, outro)

        assert projeto.modelo_ativo_id == ativo.id

    def test_oculto_nao_ativa_ate_reexibir(self, sessao, cenario):
        projeto, _ = cenario
        modelo, _ = self._dois(sessao, projeto)
        servico.ocultar(sessao, projeto, modelo)

        with pytest.raises(servico.PromocaoInvalida, match="oculto"):
            servico.ativar(sessao, projeto, modelo)

        servico.reexibir(sessao, projeto, modelo)
        servico.ativar(sessao, projeto, modelo)
        assert projeto.modelo_ativo_id == modelo.id

    def test_modelo_de_outro_projeto_nao_oculta(self, sessao, cenario, empresa):
        projeto, _ = cenario
        outro = Projeto(empresa_id=empresa.id, nome="Outro", slug="outro")
        sessao.add(outro)
        sessao.flush()
        alheio = _modelo(sessao, outro, None)

        with pytest.raises(servico.PromocaoInvalida, match="outro projeto"):
            servico.ocultar(sessao, projeto, alheio)
        assert alheio.oculto is False


class TestPromocao:
    def test_treino_nao_concluido_nao_promove(self, sessao, cenario):
        projeto, _ = cenario
        treino = Treino(projeto_id=projeto.id, nome="t1", status=StatusTreino.executando, pasta="x")
        sessao.add(treino)
        sessao.flush()

        with pytest.raises(servico.PromocaoInvalida, match="executando"):
            servico.promover(sessao, projeto, treino, "demo")

    def test_sem_best_pt_nao_promove(self, sessao, cenario, tmp_path):
        projeto, _ = cenario
        treino = Treino(
            projeto_id=projeto.id,
            nome="t1",
            status=StatusTreino.concluido,
            pasta=str(tmp_path / "run-vazio"),
            finalizado_em=datetime.now(UTC),
        )
        sessao.add(treino)
        sessao.flush()

        with pytest.raises(servico.PromocaoInvalida, match="best.pt"):
            servico.promover(sessao, projeto, treino, "demo")
