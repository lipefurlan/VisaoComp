"""Fonte `navegador`: a camera e de quem acessa e os quadros chegam pela API."""

from __future__ import annotations

import numpy as np

from app.inference.camera_worker import Fonte, Grabber
from app.services.inspecao import FONTE_NAVEGADOR


def test_grabber_navegador_entrega_o_ultimo_quadro_empurrado():
    grabber = Grabber(Fonte(tipo="navegador", endereco="navegador"))
    grabber.start()
    try:
        assert grabber.ultimo_novo(0, timeout=0.05) is None  # nada chegou ainda

        primeiro = np.zeros((4, 4, 3), dtype=np.uint8)
        segundo = np.ones((4, 4, 3), dtype=np.uint8)
        grabber.empurrar(primeiro)
        grabber.empurrar(segundo)

        pacote = grabber.ultimo_novo(0, timeout=0.5)
        assert pacote is not None
        frame, _t, contador = pacote
        # Guarda so o ultimo, como a camera de verdade: o atrasado e descartado.
        assert frame is segundo
        assert contador == 2
        # Sem quadro novo, nao repete o mesmo.
        assert grabber.ultimo_novo(contador, timeout=0.05) is None
        # E nao "termina" por falta de quadro: o navegador pode demorar.
        assert grabber.terminou is False
    finally:
        grabber.parar()
        grabber.join(timeout=2)

    assert not grabber.is_alive()


def test_fonte_navegador_nao_abre_camera_do_servidor():
    assert FONTE_NAVEGADOR.tipo == "navegador"
