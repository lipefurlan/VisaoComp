"""§17: txt validos/invalidos, conversao px<->normalizado com 6 casas, round-trip."""

from __future__ import annotations

from datetime import datetime

import pytest

from app.services.yolo import (
    Caixa,
    RotuloInvalido,
    carimbo_do_nome,
    escrever_caixas,
    ler_caixas,
    nome_original,
    normalizado_para_px,
    px_para_normalizado,
)

LINHA = "1 0.305825 0.478425 0.326861 0.413161"


class TestLeitura:
    def test_le_uma_caixa(self):
        (caixa,) = ler_caixas(LINHA, nc=2)

        assert caixa == Caixa(1, 0.305825, 0.478425, 0.326861, 0.413161)

    def test_arquivo_vazio_e_valido(self):
        """Negativo explicito: a imagem foi vista e nao tem objeto."""
        assert ler_caixas("", nc=2) == []
        assert ler_caixas("\n  \n", nc=2) == []

    def test_ignora_linhas_em_branco_entre_caixas(self):
        assert len(ler_caixas(f"{LINHA}\n\n{LINHA}\n", nc=2)) == 2

    @pytest.mark.parametrize(
        ("texto", "trecho"),
        [
            ("1 0.3 0.4 0.5", "5 campos"),
            ("1 0.3 0.4 0.5 0.6 0.7", "5 campos"),
            ("x 0.3 0.4 0.5 0.6", "nao numerico"),
            ("2 0.3 0.4 0.5 0.6", "class_id 2 fora"),
            ("-1 0.3 0.4 0.5 0.6", "class_id -1 fora"),
            ("1 1.3 0.4 0.5 0.6", "coordenada fora"),
            ("1 0.3 -0.1 0.5 0.6", "coordenada fora"),
            ("1 0.3 0.4 0.0 0.6", "> 0"),
            ("1 0.3 0.4 0.5 0.0", "> 0"),
        ],
    )
    def test_recusa_linha_invalida(self, texto, trecho):
        with pytest.raises(RotuloInvalido, match=trecho):
            ler_caixas(texto, nc=2)

    def test_erro_aponta_a_linha(self):
        """Quem importa 108 arquivos precisa saber QUAL linha quebrou."""
        with pytest.raises(RotuloInvalido, match="linha 3"):
            ler_caixas(f"{LINHA}\n{LINHA}\n9 0.3 0.4 0.5 0.6", nc=2)


class TestEscrita:
    def test_formato_tem_seis_casas(self):
        texto = escrever_caixas([Caixa(0, 0.5, 0.5, 0.25, 0.25)])

        assert texto == "0 0.500000 0.500000 0.250000 0.250000\n"

    def test_nao_usa_notacao_cientifica(self):
        """`1e-06` quebraria o parser do Ultralytics e do yolo_detect.py."""
        texto = escrever_caixas([Caixa(0, 0.000001, 0.5, 0.5, 0.5)])

        assert "e-" not in texto
        assert texto.startswith("0 0.000001 ")

    def test_round_trip_preserva_as_caixas(self):
        original = [Caixa(0, 0.305825, 0.478425, 0.326861, 0.413161), Caixa(1, 0.5, 0.5, 0.1, 0.2)]

        assert ler_caixas(escrever_caixas(original), nc=2) == original


class TestConversaoPixel:
    def test_cantos_para_centro_normalizado(self):
        assert px_para_normalizado(100, 200, 300, 400, largura=1000, altura=800) == (
            0.2,
            0.375,
            0.2,
            0.25,
        )

    def test_round_trip_pixel(self):
        cantos = (100.0, 200.0, 300.0, 400.0)
        xc, yc, w, h = px_para_normalizado(*cantos, largura=1000, altura=800)

        assert normalizado_para_px(xc, yc, w, h, largura=1000, altura=800) == pytest.approx(cantos)

    def test_cantos_invertidos_sao_normalizados(self):
        """Arrastar da direita para a esquerda no editor produz x2 < x1."""
        direto = px_para_normalizado(100, 200, 300, 400, largura=1000, altura=800)
        invertido = px_para_normalizado(300, 400, 100, 200, largura=1000, altura=800)

        assert direto == invertido

    def test_recorta_no_limite_da_imagem(self):
        """Caixa arrastada para fora nao pode virar coordenada > 1."""
        xc, yc, w, h = px_para_normalizado(-50, -50, 1200, 900, largura=1000, altura=800)

        assert (xc, yc, w, h) == (0.5, 0.5, 1.0, 1.0)

    def test_dimensao_zero_e_erro(self):
        with pytest.raises(ValueError, match="positivas"):
            px_para_normalizado(0, 0, 10, 10, largura=0, altura=100)


class TestNomeDoLabelStudio:
    def test_remove_o_prefixo_hex(self):
        assert nome_original("07bd225f-20250826_185120345_iOS.jpg") == "20250826_185120345_iOS.jpg"

    def test_preserva_nome_sem_prefixo(self):
        assert nome_original("20250826_185120_iOS.jpg") == "20250826_185120_iOS.jpg"

    def test_nao_confunde_hifen_comum_com_prefixo(self):
        assert nome_original("foto-01.jpg") == "foto-01.jpg"


class TestCarimboNoNome:
    def test_le_formato_do_iphone_com_milissegundos(self):
        assert carimbo_do_nome("20250826_185120345_iOS.jpg") == datetime(
            2025, 8, 26, 18, 51, 20, 345_000
        )

    def test_le_formato_sem_milissegundos(self):
        assert carimbo_do_nome("20250826_185120.jpg") == datetime(2025, 8, 26, 18, 51, 20)

    def test_nome_sem_carimbo(self):
        assert carimbo_do_nome("foto.jpg") is None

    def test_data_impossivel_nao_quebra(self):
        assert carimbo_do_nome("20251345_995959.jpg") is None
