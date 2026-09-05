"""§17: confirmacao por tempo x frames, expiracao, indeterminada, fracao NC
0,39 x 0,41, conf_max_nc x conf_max_geral, multiclasse de defeito, reassociacao
de id fechado e sequencia sintetica a 8 FPS.
"""

from __future__ import annotations

import pytest

from app.inference.piece_tracker import Config, Deteccao, PieceTracker, Veredito

NORMAL = ("Tubo Normal", False)
DEFEITO = ("Tubo Com Defeito", True)
DEFEITO_B = ("Tubo Rachado", True)


def det(track_id: int, classe=NORMAL, conf: float = 0.9) -> Deteccao:
    nome, eh_defeito = classe
    return Deteccao(
        track_id=track_id,
        classe_id=0 if eh_defeito else 1,
        classe_nome=nome,
        eh_defeito=eh_defeito,
        conf=conf,
        bbox=(10.0, 10.0, 50.0, 50.0),
    )


def alimentar(tracker: PieceTracker, quadros: list[tuple[float, list]]) -> list:
    """Roda uma sequencia de (ts, deteccoes) e devolve tudo que fechou."""
    fechadas = []
    for ts, deteccoes in quadros:
        fechadas.extend(tracker.atualizar(deteccoes, ts))
    return fechadas


class TestConfirmacao:
    def test_confirma_por_numero_de_frames(self):
        """A 30 FPS, 5 frames chegam antes dos 200 ms."""
        t = PieceTracker(Config(frames_confirmacao=5, t_confirmacao_ms=200))

        alimentar(t, [(n / 30, [det(1)]) for n in range(5)])
        (peca,) = t.encerrar()

        assert peca.veredito is Veredito.conforme
        assert peca.frames == 5

    def test_confirma_por_tempo_quando_o_fps_e_baixo(self):
        """A 6 FPS em CPU, 2 frames ja passam de 200 ms.

        Sem o criterio de tempo a peca ficaria quase 1 s em "rastreando" e sairia
        do quadro antes de fechar.
        """
        t = PieceTracker(Config(frames_confirmacao=5, t_confirmacao_ms=200))

        alimentar(t, [(0.0, [det(1)]), (0.25, [det(1)])])
        (peca,) = t.encerrar()

        assert peca.veredito is Veredito.conforme
        assert peca.frames == 2

    def test_sai_antes_de_confirmar_vira_indeterminada(self):
        t = PieceTracker(Config(frames_confirmacao=5, t_confirmacao_ms=200))

        alimentar(t, [(0.0, [det(1)]), (0.01, [det(1)])])
        (peca,) = t.encerrar()

        assert peca.veredito is Veredito.indeterminada
        assert peca.classe_final is None
        assert t.total_indeterminadas == 1

    def test_indeterminada_conta_mas_nao_e_nc(self):
        """Contada para o total; sem sinal, porque agir seria agir num palpite."""
        t = PieceTracker(Config(frames_confirmacao=5, t_confirmacao_ms=200))

        alimentar(t, [(0.0, [det(1, DEFEITO, 0.99)])])
        (peca,) = t.encerrar()

        assert peca.veredito is Veredito.indeterminada
        assert peca.nao_conforme is False
        assert t.total == 1


class TestExpiracao:
    def test_expira_sem_deteccao_alguma(self):
        """`_expirar` roda a cada frame, nao so quando ha deteccao.

        Se dependesse de deteccoes, a peca que sai do quadro no ultimo frame do
        video ficaria aberta para sempre.
        """
        t = PieceTracker(Config(t_esquece_ms=1000))
        alimentar(t, [(n / 30, [det(1)]) for n in range(6)])

        fechadas = t.atualizar([], 2.0)

        assert len(fechadas) == 1
        assert t.snapshot()["rastreando"] == 0

    def test_nao_expira_dentro_da_janela(self):
        t = PieceTracker(Config(t_esquece_ms=1000))
        alimentar(t, [(n / 30, [det(1)]) for n in range(6)])

        assert t.atualizar([], 0.5) == []
        assert t.snapshot()["rastreando"] == 1

    def test_pecas_simultaneas_fecham_independentes(self):
        t = PieceTracker(Config(frames_confirmacao=2, t_esquece_ms=500))
        alimentar(t, [(n / 30, [det(1), det(2)]) for n in range(4)])

        # A peça 1 continua aparecendo; a 2 sumiu no frame 3 (ts = 0,1 s).
        # Em ts = 1,0 já se passaram 900 ms sem ver a 2: ela expira NESTE frame.
        fechadas = alimentar(t, [(1.0, [det(1)])])

        assert [f.track_id for f in fechadas] == [2]
        assert t.snapshot()["rastreando"] == 1


class TestVeredito:
    def test_fracao_039_nao_e_nc(self):
        """Logo abaixo do limiar: 39 frames de defeito em 100."""
        t = PieceTracker(Config(fracao_nc_min=0.40, conf_operacao=0.5, frames_confirmacao=5))
        quadros = [(n / 30, [det(1, DEFEITO if n < 39 else NORMAL, 0.9)]) for n in range(100)]

        alimentar(t, quadros)
        (peca,) = t.encerrar()

        assert peca.fracao_nc == pytest.approx(0.39)
        assert peca.veredito is Veredito.conforme

    def test_fracao_041_e_nc(self):
        t = PieceTracker(Config(fracao_nc_min=0.40, conf_operacao=0.5, frames_confirmacao=5))
        quadros = [(n / 30, [det(1, DEFEITO if n < 41 else NORMAL, 0.9)]) for n in range(100)]

        alimentar(t, quadros)
        (peca,) = t.encerrar()

        assert peca.fracao_nc == pytest.approx(0.41)
        assert peca.veredito is Veredito.nao_conforme

    def test_normal_090_com_defeito_030_nao_e_nc(self):
        """O caso que o §11 nomeia: a confianca alta era do lado errado.

        conf_max_geral = 0,90 (da classe boa) mas conf_max_nc = 0,30, abaixo do
        limiar de operacao. Decidir pela confianca geral marcaria NC por engano.
        """
        t = PieceTracker(Config(conf_operacao=0.5, fracao_nc_min=0.40, frames_confirmacao=5))
        quadros = [(n / 30, [det(1, NORMAL, 0.90)]) for n in range(3)]
        quadros += [((3 + n) / 30, [det(1, DEFEITO, 0.30)]) for n in range(2)]

        alimentar(t, quadros)
        (peca,) = t.encerrar()

        assert peca.conf_max_geral == pytest.approx(0.90)
        assert peca.conf_max_nc == pytest.approx(0.30)
        assert peca.fracao_nc == pytest.approx(0.4)  # fração passa...
        assert peca.veredito is Veredito.conforme  # ...mas a confiança não

    def test_confianca_alta_de_defeito_e_nc(self):
        t = PieceTracker(Config(conf_operacao=0.5, fracao_nc_min=0.40, frames_confirmacao=5))
        quadros = [(n / 30, [det(1, NORMAL, 0.90)]) for n in range(3)]
        quadros += [((3 + n) / 30, [det(1, DEFEITO, 0.85)]) for n in range(2)]

        alimentar(t, quadros)
        (peca,) = t.encerrar()

        assert peca.veredito is Veredito.nao_conforme
        assert peca.classe_final == "Tubo Com Defeito"


class TestClasseFinal:
    def test_conforme_usa_voto_majoritario_geral(self):
        t = PieceTracker(Config(frames_confirmacao=3, fracao_nc_min=0.9))
        quadros = [(n / 30, [det(1, NORMAL, 0.9)]) for n in range(6)]
        quadros += [((6 + n) / 30, [det(1, DEFEITO, 0.9)]) for n in range(2)]

        alimentar(t, quadros)
        (peca,) = t.encerrar()

        assert peca.veredito is Veredito.conforme
        assert peca.classe_final == "Tubo Normal"

    def test_nc_escolhe_entre_as_classes_de_defeito(self):
        """Normal 55%, DefeitoA 25%, DefeitoB 20% - o caso do §17.

        A majoritaria absoluta e a classe boa. Como o veredito e NC, a classe
        final tem de sair das de defeito, senao a peca sairia marcada NC com o
        nome de uma classe conforme.
        """
        t = PieceTracker(Config(frames_confirmacao=3, fracao_nc_min=0.40, conf_operacao=0.5))
        quadros = [(n / 30, [det(1, NORMAL, 0.9)]) for n in range(11)]
        quadros += [((11 + n) / 30, [det(1, DEFEITO, 0.9)]) for n in range(5)]
        quadros += [((16 + n) / 30, [det(1, DEFEITO_B, 0.9)]) for n in range(4)]

        alimentar(t, quadros)
        (peca,) = t.encerrar()

        assert peca.veredito is Veredito.nao_conforme
        assert peca.classe_final == "Tubo Com Defeito"  # 5 votos > 4

    def test_empate_entre_defeitos_desempata_pela_confianca(self):
        t = PieceTracker(Config(frames_confirmacao=3, fracao_nc_min=0.40, conf_operacao=0.5))
        quadros = [(n / 30, [det(1, DEFEITO, 0.60)]) for n in range(3)]
        quadros += [((3 + n) / 30, [det(1, DEFEITO_B, 0.95)]) for n in range(3)]

        alimentar(t, quadros)
        (peca,) = t.encerrar()

        assert peca.classe_final == "Tubo Rachado"


class TestUmEventoPorPeca:
    def test_id_reassociado_depois_de_fechar_e_ignorado(self):
        """O ByteTrack reusa ids. Sem a guarda, a mesma peca fecharia duas vezes."""
        t = PieceTracker(Config(frames_confirmacao=2, t_esquece_ms=200))
        alimentar(t, [(n / 30, [det(1)]) for n in range(4)])
        fechadas = t.atualizar([], 1.0)
        assert len(fechadas) == 1

        # O mesmo id volta bem depois.
        novas = alimentar(t, [(2.0 + n / 30, [det(1)]) for n in range(4)])

        assert novas == []
        assert t.encerrar() == []
        assert t.total == 1

    def test_a_guarda_tem_tamanho_limitado(self):
        """Memoria nao pode crescer sem limite numa sessao de horas."""
        t = PieceTracker(Config(frames_confirmacao=1, t_esquece_ms=50), fps_inicial=30)
        for tid in range(200):
            t.atualizar([det(tid)], tid)

        t.encerrar()

        assert len(t._fechados) <= max(30, 30)

    def test_ajustar_fps_amplia_a_janela(self):
        t = PieceTracker(Config(), fps_inicial=8)
        assert t._limite_fechados == 30

        t.ajustar_fps(120)

        assert t._limite_fechados == 120


def test_sequencia_a_8_fps_gera_um_evento_por_peca():
    """§17: dez peças passando a 8 FPS, uma de cada vez.

    8 FPS é o cenário de contingência (inferência em CPU). Com 4 frames por peça
    nenhuma atinge `frames_confirmacao=5`, mas todas passam de 200 ms — é
    exatamente por isso que a confirmação é "tempo OU frames".
    """
    t = PieceTracker(
        Config(frames_confirmacao=5, t_confirmacao_ms=200, t_esquece_ms=300, conf_operacao=0.5),
        fps_inicial=8,
    )
    passo = 1 / 8
    ts = 0.0
    fechadas = []

    for peca_n in range(10):
        eh_defeituosa = peca_n % 3 == 0
        for _ in range(4):
            fechadas.extend(
                t.atualizar([det(peca_n, DEFEITO if eh_defeituosa else NORMAL, 0.8)], ts)
            )
            ts += passo
        # Intervalo entre peças, sem detecção nenhuma.
        for _ in range(4):
            fechadas.extend(t.atualizar([], ts))
            ts += passo

    fechadas.extend(t.encerrar())

    assert len(fechadas) == 10
    assert t.total == 10
    assert t.total_indeterminadas == 0
    assert sum(1 for f in fechadas if f.nao_conforme) == 4  # peças 0, 3, 6, 9
    assert len({f.track_id for f in fechadas}) == 10


def test_snapshot_para_o_hud():
    t = PieceTracker(Config(frames_confirmacao=2, conf_operacao=0.5, fracao_nc_min=0.4))
    alimentar(t, [(n / 30, [det(1, DEFEITO, 0.9)]) for n in range(4)])
    t.encerrar()
    alimentar(t, [(1.0 + n / 30, [det(2)]) for n in range(2)])

    estado = t.snapshot()

    assert estado["total"] == 1
    assert estado["nao_conformes"] == 1
    assert estado["rastreando"] == 1
    assert estado["por_classe"] == {"Tubo Com Defeito": 1}
