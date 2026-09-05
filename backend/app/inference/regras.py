"""Avaliacao de regras e disparo de sinais (§6.8, §11).

O DETEKTA nunca teve sinal de saida: `erros_detectados` era sempre zero e nada
saia do software. E o requisito central do plano de negocios (§3.2, "sinal de
saida de NC conectavel a automacao") - sem ele a plataforma so observa.

Duas latencias sao medidas por evento, e a diferenca entre elas importa:

- `latencia_frame_ms`  = t_sinal - t_captura_confirmacao. O custo por frame:
  inferencia + decisao + envio.
- `latencia_decisao_ms` = t_sinal - primeiro_ts. O TEMPO DE RESPOSTA: do primeiro
  frame em que a peca apareceu ate o sinal, incluindo os frames de confirmacao.
  E a que o HUD, o dashboard, a meta da linha e a monografia usam - porque e a
  que responde "quanto tempo depois da peca passar o sinal saiu?".

O modulo nao importa SQLAlchemy: recebe regras como dataclasses e devolve
resultados. Quem grava e o EventWriter.
"""

from __future__ import annotations

import hashlib
import hmac
import logging
import threading
import time
from dataclasses import dataclass, field
from typing import Protocol

log = logging.getLogger("saidas")

TENTATIVAS = 3
TIMEOUT_WEBHOOK_S = 3.0


@dataclass(frozen=True)
class Regra:
    id: int
    nome: str
    tipo: str
    classes: tuple[str, ...]
    conf_min: float
    frames_min: int
    cooldown_ms: int
    atraso_ms: int
    pulso_ms: int
    params: dict
    linha_id: int | None = None


@dataclass
class Sinal:
    regra: Regra
    evento_uuid: str
    executar_em: float
    payload: dict


@dataclass
class ResultadoSinal:
    sucesso: bool
    ack: bool = False
    resposta: str | None = None
    tentativas: int = 1
    t_sinal: float | None = None


class AcaoSaida(Protocol):
    """Contrato dos adaptadores. Serial (S) entra por aqui sem mexer no resto."""

    def executar(self, payload: dict, regra: Regra) -> ResultadoSinal: ...

    def estado_seguro(self, estado: str) -> None: ...


# ---- avaliacao ---------------------------------------------------------


class MotorDeRegras:
    """Decide quais regras disparam para uma peca fechada."""

    def __init__(self, regras: list[Regra]) -> None:
        self.regras = regras
        self._ultimo_disparo: dict[int, float] = {}

    def avaliar(self, peca, agora: float, *, linha_id: int | None = None) -> list[Sinal]:
        """Uma peca conforme nunca dispara - o sinal e de NAO conformidade."""
        if not peca.nao_conforme:
            return []

        sinais = []
        for regra in self.regras:
            if regra.linha_id is not None and regra.linha_id != linha_id:
                continue
            # Lista vazia = qualquer classe de defeito serve.
            if regra.classes and peca.classe_final not in regra.classes:
                continue
            if peca.conf_max_nc < regra.conf_min:
                continue
            if peca.frames < regra.frames_min:
                continue
            ultimo = self._ultimo_disparo.get(regra.id)
            if ultimo is not None and (agora - ultimo) * 1000 < regra.cooldown_ms:
                # Cooldown evita metralhar o CLP quando varias pecas ruins passam
                # em sequencia - e evita 200 webhooks num minuto.
                continue

            self._ultimo_disparo[regra.id] = agora
            sinais.append(
                Sinal(
                    regra=regra,
                    evento_uuid=peca.uuid,
                    executar_em=agora + regra.atraso_ms / 1000,
                    payload=self._payload(peca),
                )
            )
        return sinais

    @staticmethod
    def _payload(peca) -> dict:
        return {
            "evento_id": peca.uuid,
            "classe": peca.classe_final,
            "conf": peca.conf_max_nc,
            "fracao_nc": peca.fracao_nc,
            "frames": peca.frames,
            "primeiro_ts": peca.primeiro_ts,
        }


# ---- adaptadores -------------------------------------------------------


class Lampada:
    """Sinaleiro virtual. A UNICA parte do sistema que usa verde (ADR-005).

    Nao e um widget: e a replica de um andon de linha, o objeto que o operador
    ja le no chao de fabrica sem pensar. Guarda ate quando fica acesa; o HUD le
    esse estado.
    """

    def __init__(self) -> None:
        self._ate = 0.0
        self._estado = "apagada"
        self._trava = threading.Lock()

    def executar(self, payload: dict, regra: Regra) -> ResultadoSinal:
        agora = time.perf_counter()
        with self._trava:
            self._estado = "nc"
            self._ate = agora + regra.pulso_ms / 1000
        return ResultadoSinal(sucesso=True, ack=True, resposta="lampada acesa", t_sinal=agora)

    def estado_seguro(self, estado: str) -> None:
        with self._trava:
            self._estado = "ok" if estado == "OK" else "apagada"
            self._ate = 0.0

    def snapshot(self) -> dict:
        with self._trava:
            acesa = time.perf_counter() < self._ate
            return {"estado": self._estado if acesa else "ok", "acesa": acesa}


class Webhook:
    """POST assinado com HMAC-SHA256 (§16).

    A assinatura existe porque o endpoint do cliente precisa saber que o POST
    veio da plataforma, e nao de qualquer um que descobriu a URL. O segredo vem
    do `.env`, nunca de `params_json` - `params_json` vai para o banco e para a
    tela.
    """

    def __init__(self, segredo: str, *, cliente=None) -> None:
        self._segredo = segredo.encode()
        self._cliente = cliente

    def executar(self, payload: dict, regra: Regra) -> ResultadoSinal:
        import json

        import httpx

        url = regra.params.get("url")
        if not url or not url.startswith(("http://", "https://")):
            return ResultadoSinal(sucesso=False, resposta="URL ausente ou nao e http(s)")

        corpo = json.dumps(payload, ensure_ascii=False).encode()
        assinatura = hmac.new(self._segredo, corpo, hashlib.sha256).hexdigest()
        cabecalhos = {
            "Content-Type": "application/json",
            "X-Signature": f"sha256={assinatura}",
            "X-Evento-Id": str(payload.get("evento_id", "")),
        }

        cliente = self._cliente or httpx.Client(timeout=TIMEOUT_WEBHOOK_S)
        ultima_falha = ""
        for tentativa in range(1, TENTATIVAS + 1):
            try:
                resposta = cliente.post(url, content=corpo, headers=cabecalhos)
                t_sinal = time.perf_counter()
                if 200 <= resposta.status_code < 300:
                    return ResultadoSinal(
                        sucesso=True,
                        ack=True,
                        resposta=f"HTTP {resposta.status_code}",
                        tentativas=tentativa,
                        t_sinal=t_sinal,
                    )
                ultima_falha = f"HTTP {resposta.status_code}"
            except Exception as excecao:
                ultima_falha = repr(excecao)
            time.sleep(0.1 * tentativa)

        return ResultadoSinal(
            sucesso=False, resposta=ultima_falha, tentativas=TENTATIVAS, t_sinal=time.perf_counter()
        )

    def estado_seguro(self, estado: str) -> None:
        # Webhook nao tem estado a repor: quem tem e o lado fisico (lampada, rele).
        return


# ---- despacho ----------------------------------------------------------


@dataclass
class Despacho:
    """O que aconteceu com um sinal, pronto para virar `logs_saida`."""

    sinal: Sinal
    resultado: ResultadoSinal
    latencia_frame_ms: float | None
    latencia_decisao_ms: float | None


class OutputDispatcher:
    """Executa os sinais respeitando o atraso, e mede as duas latencias.

    Sincrono de proposito nesta versao: os adaptadores do M-nucleo (lampada e
    webhook com timeout de 3 s) sao rapidos, e uma fila com thread propria
    acrescentaria uma fonte de erro para ganhar milissegundos que ninguem nota.
    O contrato ja e o de fila; trocar depois nao muda quem chama.
    """

    def __init__(self, adaptadores: dict[str, AcaoSaida]) -> None:
        self.adaptadores = adaptadores
        self.emitidos = 0
        self.falhos = 0

    def despachar(self, sinais: list[Sinal], peca) -> list[Despacho]:
        despachos = []
        for sinal in sinais:
            atraso = sinal.executar_em - time.perf_counter()
            if atraso > 0:
                # Atraso e para dar tempo de a peca chegar no atuador (ex.: o
                # soprador fica 30 cm adiante da camera).
                time.sleep(min(atraso, 5.0))

            adaptador = self.adaptadores.get(sinal.regra.tipo)
            if adaptador is None:
                resultado = ResultadoSinal(
                    sucesso=False, resposta=f"tipo '{sinal.regra.tipo}' sem adaptador"
                )
            else:
                try:
                    resultado = adaptador.executar(sinal.payload, sinal.regra)
                except Exception as excecao:
                    log.exception("adaptador %s falhou", sinal.regra.tipo)
                    resultado = ResultadoSinal(sucesso=False, resposta=repr(excecao))

            if resultado.sucesso:
                self.emitidos += 1
            else:
                self.falhos += 1

            t_sinal = resultado.t_sinal or time.perf_counter()
            despachos.append(
                Despacho(
                    sinal=sinal,
                    resultado=resultado,
                    latencia_frame_ms=(
                        (t_sinal - peca.t_captura_confirmacao) * 1000
                        if peca.t_captura_confirmacao is not None
                        else None
                    ),
                    latencia_decisao_ms=(t_sinal - peca.primeiro_ts) * 1000,
                )
            )
        return despachos

    def estado_seguro(self, estado: str) -> None:
        """Ao encerrar ou falhar, deixa as saidas num estado conhecido."""
        for adaptador in self.adaptadores.values():
            try:
                adaptador.estado_seguro(estado)
            except Exception:
                log.exception("estado seguro falhou")


@dataclass
class Latencias:
    """Janela deslizante para o p50/p95 do HUD."""

    tamanho: int = 100
    decisao: list[float] = field(default_factory=list)
    frame: list[float] = field(default_factory=list)

    def registrar(self, decisao_ms: float | None, frame_ms: float | None) -> None:
        for serie, valor in ((self.decisao, decisao_ms), (self.frame, frame_ms)):
            if valor is None:
                continue
            serie.append(valor)
            if len(serie) > self.tamanho:
                del serie[0]

    def p50_p95(self) -> dict:
        return {
            "decisao_p50": _percentil(self.decisao, 50),
            "decisao_p95": _percentil(self.decisao, 95),
            "frame_p50": _percentil(self.frame, 50),
        }


def _percentil(valores: list[float], p: int) -> float | None:
    if not valores:
        return None
    ordenados = sorted(valores)
    indice = min(len(ordenados) - 1, int(round((p / 100) * (len(ordenados) - 1))))
    return round(ordenados[indice], 1)
