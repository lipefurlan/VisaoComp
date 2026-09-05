"""§17: condicoes sobre classe_final e conf_max_nc, cooldown, atraso, pulso,
estado seguro, linha_id - e as duas latencias.
"""

from __future__ import annotations

import hashlib
import hmac
import json
from dataclasses import dataclass

import pytest

from app.inference.regras import (
    Lampada,
    Latencias,
    MotorDeRegras,
    OutputDispatcher,
    Regra,
    ResultadoSinal,
    Webhook,
)


@dataclass
class PecaFalsa:
    uuid: str = "e-1"
    nao_conforme: bool = True
    classe_final: str | None = "Tubo Com Defeito"
    conf_max_nc: float = 0.9
    fracao_nc: float = 0.8
    frames: int = 10
    primeiro_ts: float = 0.0
    t_captura_confirmacao: float | None = 0.05


def regra(**campos) -> Regra:
    base = {
        "id": 1,
        "nome": "NC acende lampada",
        "tipo": "lampada",
        "classes": (),
        "conf_min": 0.5,
        "frames_min": 1,
        "cooldown_ms": 0,
        "atraso_ms": 0,
        "pulso_ms": 2000,
        "params": {},
        "linha_id": None,
    }
    return Regra(**{**base, **campos})


class TestAvaliacao:
    def test_peca_conforme_nunca_dispara(self):
        """O sinal e de NAO conformidade: peca boa nao aciona nada."""
        motor = MotorDeRegras([regra()])

        assert motor.avaliar(PecaFalsa(nao_conforme=False), 0.0) == []

    def test_nc_dispara(self):
        motor = MotorDeRegras([regra()])

        assert len(motor.avaliar(PecaFalsa(), 0.0)) == 1

    def test_confianca_abaixo_do_minimo_nao_dispara(self):
        motor = MotorDeRegras([regra(conf_min=0.95)])

        assert motor.avaliar(PecaFalsa(conf_max_nc=0.90), 0.0) == []

    def test_usa_conf_max_nc_e_nao_a_geral(self):
        """A regra le a confianca das classes de DEFEITO, como o veredito."""
        motor = MotorDeRegras([regra(conf_min=0.8)])

        assert motor.avaliar(PecaFalsa(conf_max_nc=0.85), 0.0) != []
        assert motor.avaliar(PecaFalsa(conf_max_nc=0.30), 1.0) == []

    def test_frames_minimos(self):
        motor = MotorDeRegras([regra(frames_min=20)])

        assert motor.avaliar(PecaFalsa(frames=10), 0.0) == []

    def test_lista_de_classes_vazia_aceita_qualquer_defeito(self):
        motor = MotorDeRegras([regra(classes=())])

        assert motor.avaliar(PecaFalsa(classe_final="Qualquer Coisa"), 0.0) != []

    def test_lista_de_classes_filtra(self):
        motor = MotorDeRegras([regra(classes=("Tubo Rachado",))])

        assert motor.avaliar(PecaFalsa(classe_final="Tubo Com Defeito"), 0.0) == []
        assert motor.avaliar(PecaFalsa(classe_final="Tubo Rachado"), 1.0) != []

    def test_regra_de_outra_linha_e_ignorada(self):
        motor = MotorDeRegras([regra(linha_id=7)])

        assert motor.avaliar(PecaFalsa(), 0.0, linha_id=3) == []
        assert motor.avaliar(PecaFalsa(), 1.0, linha_id=7) != []

    def test_regra_sem_linha_vale_para_todas(self):
        motor = MotorDeRegras([regra(linha_id=None)])

        assert motor.avaliar(PecaFalsa(), 0.0, linha_id=99) != []


class TestCooldown:
    def test_segura_disparos_seguidos(self):
        """Evita metralhar o CLP quando varias pecas ruins passam em sequencia."""
        motor = MotorDeRegras([regra(cooldown_ms=1000)])

        assert motor.avaliar(PecaFalsa(), 0.0) != []
        assert motor.avaliar(PecaFalsa(uuid="e-2"), 0.5) == []

    def test_libera_depois_do_cooldown(self):
        motor = MotorDeRegras([regra(cooldown_ms=1000)])
        motor.avaliar(PecaFalsa(), 0.0)

        assert motor.avaliar(PecaFalsa(uuid="e-2"), 1.5) != []

    def test_cooldown_e_por_regra(self):
        motor = MotorDeRegras([regra(id=1, cooldown_ms=5000), regra(id=2, cooldown_ms=0)])
        motor.avaliar(PecaFalsa(), 0.0)

        sinais = motor.avaliar(PecaFalsa(uuid="e-2"), 0.1)

        assert [s.regra.id for s in sinais] == [2]


class TestLampada:
    def test_acende_e_apaga_sozinha(self):
        lampada = Lampada()

        lampada.executar({}, regra(pulso_ms=50))
        aceso = lampada.snapshot()

        assert aceso["acesa"] is True
        assert aceso["estado"] == "nc"

    def test_estado_seguro_ao_encerrar(self):
        """Encerrar a sessao nao pode deixar o sinaleiro travado em vermelho."""
        lampada = Lampada()
        lampada.executar({}, regra())

        lampada.estado_seguro("OK")

        assert lampada.snapshot() == {"estado": "ok", "acesa": False}


class TestWebhook:
    class _ClienteFalso:
        def __init__(self, status=200, erro=None):
            self.status = status
            self.erro = erro
            self.chamadas = []

        def post(self, url, content, headers):
            self.chamadas.append((url, content, headers))
            if self.erro:
                raise self.erro
            return type("R", (), {"status_code": self.status})()

    def test_assina_o_corpo_com_hmac(self):
        """O endpoint do cliente precisa saber que o POST veio da plataforma."""
        cliente = self._ClienteFalso()
        webhook = Webhook("segredo-do-env", cliente=cliente)
        carga = {"evento_id": "e-1", "classe": "Tubo Com Defeito"}

        webhook.executar(carga, regra(tipo="webhook", params={"url": "https://x.test/nc"}))

        _url, corpo, cabecalhos = cliente.chamadas[0]
        esperado = hmac.new(b"segredo-do-env", corpo, hashlib.sha256).hexdigest()
        assert cabecalhos["X-Signature"] == f"sha256={esperado}"
        assert cabecalhos["X-Evento-Id"] == "e-1"
        assert json.loads(corpo)["classe"] == "Tubo Com Defeito"

    def test_url_ausente_falha_sem_tentar(self):
        cliente = self._ClienteFalso()
        webhook = Webhook("s", cliente=cliente)

        r = webhook.executar({}, regra(tipo="webhook", params={}))

        assert r.sucesso is False
        assert cliente.chamadas == []

    def test_url_nao_http_e_recusada(self):
        """§16: apenas http(s). `file://` leria disco do servidor."""
        webhook = Webhook("s", cliente=self._ClienteFalso())

        r = webhook.executar({}, regra(tipo="webhook", params={"url": "file:///etc/passwd"}))

        assert r.sucesso is False

    def test_repete_ate_tres_vezes_e_desiste(self):
        cliente = self._ClienteFalso(status=500)
        webhook = Webhook("s", cliente=cliente)

        r = webhook.executar({}, regra(tipo="webhook", params={"url": "https://x.test/nc"}))

        assert r.sucesso is False
        assert r.tentativas == 3
        assert len(cliente.chamadas) == 3

    def test_status_2xx_e_sucesso(self):
        webhook = Webhook("s", cliente=self._ClienteFalso(status=204))

        r = webhook.executar({}, regra(tipo="webhook", params={"url": "https://x.test/nc"}))

        assert r.sucesso is True
        assert r.ack is True


class TestDespacho:
    def test_mede_as_duas_latencias(self):
        """A de decisao inclui os frames de confirmacao; a de frame nao."""
        despachante = OutputDispatcher({"lampada": Lampada()})
        motor = MotorDeRegras([regra()])
        peca = PecaFalsa(primeiro_ts=0.0, t_captura_confirmacao=0.05)

        (despacho,) = despachante.despachar(motor.avaliar(peca, 0.0), peca)

        assert despacho.latencia_decisao_ms > despacho.latencia_frame_ms
        assert despacho.resultado.sucesso is True

    def test_sem_confirmacao_nao_ha_latencia_de_frame(self):
        despachante = OutputDispatcher({"lampada": Lampada()})
        motor = MotorDeRegras([regra()])
        peca = PecaFalsa(t_captura_confirmacao=None)

        (despacho,) = despachante.despachar(motor.avaliar(peca, 0.0), peca)

        assert despacho.latencia_frame_ms is None
        assert despacho.latencia_decisao_ms is not None

    def test_tipo_sem_adaptador_falha_sem_derrubar(self):
        despachante = OutputDispatcher({})
        motor = MotorDeRegras([regra(tipo="serial")])
        peca = PecaFalsa()

        (despacho,) = despachante.despachar(motor.avaliar(peca, 0.0), peca)

        assert despacho.resultado.sucesso is False
        assert despachante.falhos == 1

    def test_adaptador_que_explode_nao_derruba_a_inspecao(self):
        class Explosivo:
            def executar(self, payload, regra):
                raise RuntimeError("porta serial sumiu")

            def estado_seguro(self, estado):
                pass

        despachante = OutputDispatcher({"lampada": Explosivo()})
        motor = MotorDeRegras([regra()])
        peca = PecaFalsa()

        (despacho,) = despachante.despachar(motor.avaliar(peca, 0.0), peca)

        assert despacho.resultado.sucesso is False
        assert "porta serial sumiu" in despacho.resultado.resposta

    def test_estado_seguro_alcanca_todos_os_adaptadores(self):
        lampada = Lampada()
        despachante = OutputDispatcher({"lampada": lampada})
        lampada.executar({}, regra())

        despachante.estado_seguro("OK")

        assert lampada.snapshot()["acesa"] is False


class TestLatencias:
    def test_p50_e_p95(self):
        janela = Latencias()
        for valor in range(1, 101):
            janela.registrar(float(valor), float(valor) / 2)

        medidas = janela.p50_p95()

        assert medidas["decisao_p50"] == pytest.approx(50.0, abs=1)
        assert medidas["decisao_p95"] == pytest.approx(95.0, abs=1)
        assert medidas["frame_p50"] == pytest.approx(25.0, abs=1)

    def test_janela_e_limitada(self):
        """Sessao de horas nao pode crescer memoria sem limite."""
        janela = Latencias(tamanho=10)
        for valor in range(100):
            janela.registrar(float(valor), None)

        assert len(janela.decisao) == 10

    def test_sem_dados_devolve_none(self):
        assert Latencias().p50_p95()["decisao_p50"] is None


def test_resultado_sinal_tem_default_seguro():
    """Um resultado sem campos preenchidos e uma falha, nao um sucesso."""
    assert ResultadoSinal(sucesso=False).ack is False
