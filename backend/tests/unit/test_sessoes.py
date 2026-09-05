"""Inferencia de blocos de captura por intervalo (§6.2).

O caso de referencia e o dataset real: 108 fotos de 26/08/2025 que o plano (§2.1)
diz formarem 4 blocos de 2, 2, 86 e 18 imagens, com gaps de 29,9 / 8,7 / 5,3 min.
"""

from __future__ import annotations

from datetime import datetime, timedelta

from app.services.sessoes import inferir_blocos


def em(hora: str) -> datetime:
    return datetime.strptime(f"2025-08-26 {hora}", "%Y-%m-%d %H:%M:%S")


def test_lista_vazia():
    assert inferir_blocos([]) == []


def test_um_arquivo_vira_um_bloco():
    (bloco,) = inferir_blocos([("a.jpg", em("17:58:00"))])

    assert bloco.numero == 1
    assert bloco.arquivos == ["a.jpg"]
    assert bloco.inicio == bloco.fim


def test_fotos_seguidas_ficam_no_mesmo_bloco():
    (bloco,) = inferir_blocos(
        [("a.jpg", em("18:00:00")), ("b.jpg", em("18:01:00")), ("c.jpg", em("18:02:30"))]
    )

    assert bloco.arquivos == ["a.jpg", "b.jpg", "c.jpg"]


def test_gap_maior_que_tres_minutos_abre_bloco():
    blocos = inferir_blocos([("a.jpg", em("18:00:00")), ("b.jpg", em("18:03:01"))])

    assert len(blocos) == 2


def test_gap_de_exatamente_tres_minutos_nao_abre():
    """O corte e `> gap`, nao `>=`: 3 min cravados ainda e a mesma sessao."""
    blocos = inferir_blocos([("a.jpg", em("18:00:00")), ("b.jpg", em("18:03:00"))])

    assert len(blocos) == 1


def test_entrada_fora_de_ordem_e_ordenada():
    """O `rglob` do import nao garante ordem cronologica."""
    blocos = inferir_blocos([("z.jpg", em("18:02:00")), ("a.jpg", em("18:00:00"))])

    assert len(blocos) == 1
    assert blocos[0].arquivos == ["a.jpg", "z.jpg"]


def test_nome_do_bloco_mostra_o_intervalo():
    (bloco,) = inferir_blocos([("a.jpg", em("18:37:10")), ("b.jpg", em("18:39:40"))])

    assert bloco.nome == "bloco 1 (18:37–18:39)"


def test_gap_configuravel():
    entrada = [("a.jpg", em("18:00:00")), ("b.jpg", em("18:10:00"))]

    assert len(inferir_blocos(entrada, gap=timedelta(minutes=3))) == 2
    assert len(inferir_blocos(entrada, gap=timedelta(minutes=30))) == 1


def test_reproduz_os_quatro_blocos_do_dataset_real():
    """Gaps de 29,9 / 8,7 / 5,3 min entre os blocos de 2, 2, 86 e 18 (§2.1)."""
    fotos: list[tuple[str, datetime]] = []
    inicios = [("17:58:00", 2), ("18:29:00", 2), ("18:37:00", 86), ("18:50:00", 18)]
    for indice, (comeco, quantidade) in enumerate(inicios):
        base = em(comeco)
        for n in range(quantidade):
            # 5 s entre fotos: dentro de um bloco ninguem espera 3 min.
            fotos.append((f"b{indice}_{n}.jpg", base + timedelta(seconds=5 * n)))

    blocos = inferir_blocos(fotos)

    assert [len(b.arquivos) for b in blocos] == [2, 2, 86, 18]
    assert [b.numero for b in blocos] == [1, 2, 3, 4]
