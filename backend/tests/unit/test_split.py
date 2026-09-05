"""§17: aleatorio deterministico por seed; por sessao garante classe na validacao;
recusa com 1 sessao distinta; `incluir_sem_rotulo=false` exclui `sem_rotulo` e
mantem `sem_objetos`.
"""

from __future__ import annotations

import pytest

from app.services.split import (
    ImagemParaSplit,
    Particao,
    SplitImpossivel,
    contar_sessoes_distintas,
    dividir_aleatorio,
    dividir_por_sessao,
    elegiveis,
)


def imagem(
    id_: int,
    sessao: int,
    *,
    cena: str | None = None,
    classes: tuple[int, ...] = (0,),
    sem_rotulo: bool = False,
    sem_objetos: bool = False,
) -> ImagemParaSplit:
    return ImagemParaSplit(
        id=id_,
        sessao_id=sessao,
        chave_cena=(cena or f"cena-{sessao}",),
        classes=classes,
        sem_rotulo=sem_rotulo,
        sem_objetos=sem_objetos,
    )


def sessao(sessao_id: int, quantidade: int, *, inicio: int = 0, **kwargs):
    return [imagem(inicio + n, sessao_id, **kwargs) for n in range(quantidade)]


class TestElegiveis:
    def test_sem_rotulo_fica_de_fora_por_padrao(self):
        """ "Nao rotulei ainda" nao e "nao tem objeto": tratar como negativo
        ensina o modelo a nao detectar."""
        imagens = [imagem(1, 1), imagem(2, 1, sem_rotulo=True)]

        assert [i.id for i in elegiveis(imagens)] == [1]

    def test_sem_rotulo_entra_quando_pedido(self):
        imagens = [imagem(1, 1), imagem(2, 1, sem_rotulo=True)]

        assert len(elegiveis(imagens, incluir_sem_rotulo=True)) == 2

    def test_sem_objetos_entra_sempre(self):
        """Negativo explicito: alguem olhou e disse que nao ha objeto."""
        imagens = [imagem(1, 1), imagem(2, 1, classes=(), sem_objetos=True)]

        assert len(elegiveis(imagens)) == 2


class TestAleatorio:
    def test_mesma_seed_da_mesma_divisao(self):
        imagens = sessao(1, 20)

        a = dividir_aleatorio(imagens, seed=42)
        b = dividir_aleatorio(imagens, seed=42)

        assert a.particoes == b.particoes

    def test_seeds_diferentes_dao_divisoes_diferentes(self):
        imagens = sessao(1, 40)

        a = dividir_aleatorio(imagens, seed=0)
        b = dividir_aleatorio(imagens, seed=7)

        assert a.particoes != b.particoes

    def test_ordem_de_entrada_nao_muda_o_resultado(self):
        """O `rglob` do import nao garante ordem; a divisao nao pode depender disso."""
        imagens = sessao(1, 20)

        assert dividir_aleatorio(imagens, seed=3).particoes == (
            dividir_aleatorio(list(reversed(imagens)), seed=3).particoes
        )

    def test_respeita_a_proporcao(self):
        resultado = dividir_aleatorio(sessao(1, 100), proporcao_treino=0.9, seed=1)

        assert resultado.contagem() == {"train": 90, "val": 10, "test": 0}

    def test_validacao_nunca_fica_vazia(self):
        resultado = dividir_aleatorio(sessao(1, 3), proporcao_treino=0.99, seed=1)

        assert len(resultado.ids(Particao.val)) >= 1

    def test_avisa_que_infla_as_metricas(self):
        resultado = dividir_aleatorio(sessao(1, 20), seed=1)

        assert any("uma unica cena" in t for t in resultado.limitacoes)

    def test_sem_imagens_e_erro(self):
        with pytest.raises(SplitImpossivel, match="nenhuma imagem"):
            dividir_aleatorio([])


class TestPorSessao:
    def test_recusa_com_uma_sessao_distinta(self):
        """O caso do dataset de tubos hoje: 4 blocos, mas uma cena so."""
        imagens = sessao(1, 10, cena="26/08 bancada") + sessao(
            2, 10, cena="26/08 bancada", inicio=100
        )

        with pytest.raises(SplitImpossivel, match="1 sessao de captura distinta"):
            dividir_por_sessao(imagens)

    def test_nenhuma_sessao_fica_dividida(self):
        imagens = sessao(1, 30) + sessao(2, 20, inicio=100) + sessao(3, 10, inicio=200)

        resultado = dividir_por_sessao(imagens, proporcao_treino=0.8)

        for sessao_id in (1, 2, 3):
            particoes = {resultado.particoes[i.id] for i in imagens if i.sessao_id == sessao_id}
            assert len(particoes) == 1, f"sessao {sessao_id} caiu em mais de uma particao"

    def test_garante_todas_as_classes_na_validacao(self):
        imagens = (
            sessao(1, 30, classes=(0, 1))
            + sessao(2, 10, inicio=100, classes=(0,))
            + sessao(3, 10, inicio=200, classes=(0, 1))
        )

        resultado = dividir_por_sessao(imagens, proporcao_treino=0.7)

        na_val = {
            c for i in imagens if resultado.particoes[i.id] is Particao.val for c in i.classes
        }
        assert na_val == {0, 1}

    def test_sessao_de_validacao_fixada_manualmente(self):
        imagens = sessao(1, 30) + sessao(2, 20, inicio=100) + sessao(3, 10, inicio=200)

        resultado = dividir_por_sessao(imagens, sessoes_val=[2])

        assert resultado.sessoes_val == [2]
        assert all(resultado.particoes[i.id] is Particao.val for i in imagens if i.sessao_id == 2)

    def test_teste_congelado(self):
        """Como o dataset v2 congela a celular-D: nunca entra em treino nem val."""
        imagens = sessao(1, 30) + sessao(2, 20, inicio=100) + sessao(3, 10, inicio=200)

        resultado = dividir_por_sessao(imagens, sessoes_val=[2], sessoes_teste=[3])

        assert resultado.contagem() == {"train": 30, "val": 20, "test": 10}

    def test_mesma_sessao_em_val_e_teste_e_erro(self):
        imagens = sessao(1, 10) + sessao(2, 10, inicio=100)

        with pytest.raises(SplitImpossivel, match="validacao e teste"):
            dividir_por_sessao(imagens, sessoes_val=[2], sessoes_teste=[2])

    def test_sessao_inexistente_e_erro(self):
        imagens = sessao(1, 10) + sessao(2, 10, inicio=100)

        with pytest.raises(SplitImpossivel, match="nao tem imagens"):
            dividir_por_sessao(imagens, sessoes_val=[99])

    def test_deterministico_com_a_mesma_seed(self):
        imagens = sessao(1, 30) + sessao(2, 20, inicio=100) + sessao(3, 10, inicio=200)

        a = dividir_por_sessao(imagens, seed=5)
        b = dividir_por_sessao(imagens, seed=5)

        assert a.particoes == b.particoes


class TestLimitacoes:
    def test_avisa_falta_de_teste_independente(self):
        imagens = sessao(1, 40) + sessao(2, 30, inicio=100)

        resultado = dividir_por_sessao(imagens)

        assert any("teste independente" in t for t in resultado.limitacoes)

    def test_avisa_validacao_pequena(self):
        imagens = sessao(1, 100) + sessao(2, 12, inicio=200)

        resultado = dividir_por_sessao(imagens, sessoes_val=[2])

        assert any("variancia" in t for t in resultado.limitacoes)

    def test_avisa_quando_treino_e_validacao_sao_a_mesma_cena(self):
        """Tres sessoes em duas cenas (A, A, B), com uma das A fixada na validacao.

        O portao de cenas distintas passa - ha duas cenas -, mas treino e
        validacao acabam compartilhando a cena A, e separar por sessao nao esta
        evitando vazamento nenhum. E exatamente o caso que o aviso existe para
        pegar; com apenas duas sessoes da mesma cena ele seria inalcancavel,
        porque o portao rejeitaria antes.
        """
        imagens = (
            sessao(1, 40, cena="26/08 bancada")
            + sessao(2, 30, cena="26/08 bancada", inicio=100)
            + sessao(3, 30, cena="03/09 rig", inicio=200)
        )

        resultado = dividir_por_sessao(imagens, sessoes_val=[2])

        assert any("mesma cena" in t for t in resultado.limitacoes)

    def test_nao_avisa_de_cena_quando_sao_diferentes(self):
        imagens = sessao(1, 40, cena="26/08 bancada") + sessao(2, 30, cena="03/09 rig", inicio=100)

        resultado = dividir_por_sessao(imagens)

        assert not any("mesma cena" in t for t in resultado.limitacoes)


def test_contagem_de_cenas_ignora_ids_de_sessao():
    imagens = sessao(1, 5, cena="mesma") + sessao(2, 5, cena="mesma", inicio=100)

    assert contar_sessoes_distintas(imagens) == 1
