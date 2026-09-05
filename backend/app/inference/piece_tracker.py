"""Contagem por peca e veredito de conformidade (§11).

O DETEKTA contava por NOME DE CLASSE com dedupe de 1 segundo: duas pecas iguais
passando em sequencia viravam uma, e a mesma peca vista por 2 segundos virava
duas. Aqui a unidade e o `track_id` do ByteTrack, e cada peca gera EXATAMENTE um
evento.

Tres decisoes que parecem detalhe e nao sao:

1. **`conf_max_nc`, nao `conf_max_geral`.** Uma peca vista como "Normal 0,90" em
   tres frames e "Defeito 0,30" em dois nao pode virar nao conformidade so
   porque a confianca maxima da peca foi 0,90 - essa confianca era do lado
   errado. O que decide e a maior confianca ENTRE AS CLASSES DE DEFEITO.

2. **Confirmacao por tempo OU frames, o que vier primeiro.** A 27 FPS os dois
   criterios dao no mesmo; a 6 FPS em CPU, exigir 5 frames deixaria a peca quase
   um segundo em "rastreando" e ela sairia do quadro antes de fechar.

3. **Um evento por track, garantido por um conjunto de ids ja fechados.** O
   ByteTrack reassocia ids depois de perder e reencontrar um objeto; sem essa
   guarda, a mesma peca fecharia duas vezes.

Modulo puro: nao importa OpenCV, FastAPI nem SQLAlchemy, e nao sabe o que e um
frame. Recebe deteccoes e devolve pecas fechadas - por isso da para testar a
contagem inteira sem camera e sem GPU (§17).
"""

from __future__ import annotations

import enum
from collections import Counter, OrderedDict
from dataclasses import dataclass, field

# Quantas peças fechadas ficam lembradas para barrar reassociação de id.
# ~1 s de frames, recalculado quando o FPS medido muda.
IDS_FECHADOS_MIN = 30


class Veredito(enum.StrEnum):
    conforme = "conforme"
    nao_conforme = "nao_conforme"
    # Saiu do quadro antes de acumular evidência suficiente. É contada, mas não
    # dispara sinal: agir sobre ela seria agir sobre um palpite.
    indeterminada = "indeterminada"


@dataclass(frozen=True)
class Deteccao:
    """Uma caixa num frame, já associada a um track pelo ByteTrack."""

    track_id: int
    classe_id: int
    classe_nome: str
    eh_defeito: bool
    conf: float
    bbox: tuple[float, float, float, float]


@dataclass
class Config:
    conf_operacao: float = 0.50
    frames_confirmacao: int = 5
    t_confirmacao_ms: int = 200
    fracao_nc_min: float = 0.40
    t_esquece_ms: int = 1000


@dataclass
class Peca:
    """Estado acumulado de um `track_id` ao longo dos frames."""

    track_id: int
    primeiro_ts: float
    ultimo_ts: float
    frames: int = 0
    frames_nc: int = 0
    votos: Counter = field(default_factory=Counter)
    soma_conf_por_classe: dict[str, float] = field(default_factory=dict)
    defeituosas: set[str] = field(default_factory=set)
    conf_max_nc: float = 0.0
    conf_max_geral: float = 0.0
    bbox: tuple[float, float, float, float] = (0.0, 0.0, 0.0, 0.0)
    classe_final_id: int | None = None
    t_captura_confirmacao: float | None = None
    confirmada: bool = False

    @property
    def fracao_nc(self) -> float:
        return self.frames_nc / self.frames if self.frames else 0.0

    @property
    def duracao_ms(self) -> float:
        return (self.ultimo_ts - self.primeiro_ts) * 1000


@dataclass
class PecaFechada:
    """O que vira um evento. Sem referência a frame: quem recorta é o worker."""

    track_id: int
    veredito: Veredito
    nao_conforme: bool
    classe_final_id: int | None
    classe_final: str | None
    conf_max_nc: float
    conf_max_geral: float
    conf_media: float
    fracao_nc: float
    frames: int
    bbox: tuple[float, float, float, float]
    primeiro_ts: float
    t_captura_confirmacao: float | None
    # Decomposicao da latencia de decisao, para a monografia poder explicar o
    # numero em vez de so reporta-lo:
    #   latencia_decisao = permanencia + espera_de_expiracao + despacho
    # `permanencia` e da CENA (quanto tempo a peca ficou visivel), nao do
    # sistema; `espera_expiracao` e o t_esquece_ms, que e escolha nossa.
    permanencia_ms: float = 0.0
    espera_expiracao_ms: float = 0.0


class PieceTracker:
    def __init__(self, config: Config, *, fps_inicial: float = 30.0) -> None:
        self.config = config
        self._abertas: dict[int, Peca] = {}
        self._fechados: OrderedDict[int, None] = OrderedDict()
        self._limite_fechados = IDS_FECHADOS_MIN
        self.ajustar_fps(fps_inicial)

        self.total = 0
        self.total_nc = 0
        self.total_indeterminadas = 0
        self.por_classe: Counter = Counter()

    def ajustar_fps(self, fps: float) -> None:
        """`track_buffer` ~= 1 s de frames. Ao cair para CPU o FPS despenca e a
        janela precisa acompanhar, senão a guarda de reassociação some."""
        self._limite_fechados = max(IDS_FECHADOS_MIN, int(fps))

    # ---- ciclo por frame -----------------------------------------------

    def atualizar(self, deteccoes: list[Deteccao], ts: float) -> list[PecaFechada]:
        """Consome um frame e devolve as peças fechadas NESTE frame.

        `ts` é o instante de captura do frame, não o de agora: a latência é
        medida a partir de quando o frame ficou disponível no software.
        """
        for deteccao in deteccoes:
            if deteccao.track_id in self._fechados:
                # O ByteTrack reassociou um id que já virou evento. Ignorar é o
                # que garante "uma peça, um evento".
                continue
            self._acumular(deteccao, ts)

        return self._expirar(ts)

    def _acumular(self, d: Deteccao, ts: float) -> None:
        peca = self._abertas.get(d.track_id)
        if peca is None:
            peca = Peca(track_id=d.track_id, primeiro_ts=ts, ultimo_ts=ts)
            self._abertas[d.track_id] = peca

        peca.ultimo_ts = ts
        peca.frames += 1
        peca.bbox = d.bbox
        peca.votos[d.classe_nome] += 1
        peca.soma_conf_por_classe[d.classe_nome] = (
            peca.soma_conf_por_classe.get(d.classe_nome, 0.0) + d.conf
        )
        peca.conf_max_geral = max(peca.conf_max_geral, d.conf)

        if d.eh_defeito:
            peca.frames_nc += 1
            peca.defeituosas.add(d.classe_nome)
            # A confiança que decide NC é só a das classes de defeito.
            peca.conf_max_nc = max(peca.conf_max_nc, d.conf)

        if not peca.confirmada and self._confirmou(peca):
            peca.confirmada = True
            peca.t_captura_confirmacao = ts

    def _confirmou(self, peca: Peca) -> bool:
        """Tempo OU frames, o que vier primeiro."""
        return (
            peca.frames >= self.config.frames_confirmacao
            or peca.duracao_ms >= self.config.t_confirmacao_ms
        )

    def _expirar(self, ts: float) -> list[PecaFechada]:
        """Fecha tracks sem detecção há mais de `t_esquece_ms`.

        Roda a CADA frame, mesmo sem detecção nenhuma: se dependesse de haver
        detecções, uma peça que sai do quadro no último frame do vídeo ficaria
        aberta para sempre e nunca viraria evento.
        """
        vencidos = [
            tid
            for tid, p in self._abertas.items()
            if (ts - p.ultimo_ts) * 1000 > self.config.t_esquece_ms
        ]
        return [self._fechar(self._abertas.pop(tid), ts) for tid in vencidos]

    def encerrar(self) -> list[PecaFechada]:
        """Fecha tudo que sobrou. Chamado ao terminar a sessão ou o vídeo."""
        pendentes = list(self._abertas.values())
        self._abertas.clear()
        return [self._fechar(p) for p in pendentes]

    # ---- veredito -------------------------------------------------------

    def _fechar(self, peca: Peca, ts_fechamento: float | None = None) -> PecaFechada:
        self._lembrar_fechado(peca.track_id)

        if not peca.confirmada:
            veredito = Veredito.indeterminada
            nome_final = None
        else:
            # Duas condições, e as duas precisam valer: evidência repetida
            # (fração) e evidência forte (confiança da classe de defeito).
            eh_nc = (
                peca.fracao_nc >= self.config.fracao_nc_min
                and peca.conf_max_nc >= self.config.conf_operacao
            )
            veredito = Veredito.nao_conforme if eh_nc else Veredito.conforme
            nome_final = self._classe_final(peca, eh_nc)

        fechada = PecaFechada(
            track_id=peca.track_id,
            veredito=veredito,
            nao_conforme=veredito is Veredito.nao_conforme,
            classe_final_id=None,
            classe_final=nome_final,
            conf_max_nc=round(peca.conf_max_nc, 4),
            conf_max_geral=round(peca.conf_max_geral, 4),
            conf_media=round(self._conf_media(peca), 4),
            fracao_nc=round(peca.fracao_nc, 4),
            frames=peca.frames,
            bbox=peca.bbox,
            primeiro_ts=peca.primeiro_ts,
            t_captura_confirmacao=peca.t_captura_confirmacao,
            permanencia_ms=round(peca.duracao_ms, 1),
            espera_expiracao_ms=round(ts_fechamento - peca.ultimo_ts, 4) * 1000
            if ts_fechamento is not None
            else 0.0,
        )

        self.total += 1
        if veredito is Veredito.nao_conforme:
            self.total_nc += 1
        elif veredito is Veredito.indeterminada:
            self.total_indeterminadas += 1
        if nome_final:
            self.por_classe[nome_final] += 1
        return fechada

    def _classe_final(self, peca: Peca, eh_nc: bool) -> str | None:
        """Se NC, a classe de defeito majoritária; senão, a majoritária geral.

        Restringir às classes de defeito quando o veredito é NC evita o
        contrassenso de uma peça marcada não conforme rotulada com o nome de uma
        classe boa só porque essa apareceu em mais frames.
        """
        candidatas = (
            {n: v for n, v in peca.votos.items() if n in peca.defeituosas}
            if eh_nc
            else dict(peca.votos)
        )
        if not candidatas:
            return None
        # Desempate pela maior confiança média, não pela ordem do dicionário.
        return max(
            candidatas,
            key=lambda nome: (
                candidatas[nome],
                peca.soma_conf_por_classe.get(nome, 0.0) / max(1, peca.votos[nome]),
            ),
        )

    @staticmethod
    def _conf_media(peca: Peca) -> float:
        if not peca.frames:
            return 0.0
        return sum(peca.soma_conf_por_classe.values()) / peca.frames

    def _lembrar_fechado(self, track_id: int) -> None:
        self._fechados[track_id] = None
        self._fechados.move_to_end(track_id)
        while len(self._fechados) > self._limite_fechados:
            self._fechados.popitem(last=False)

    # ---- leitura --------------------------------------------------------

    def snapshot(self) -> dict:
        """Estado para o HUD. Só números — a tela não conhece as peças."""
        return {
            "total": self.total,
            "nao_conformes": self.total_nc,
            "indeterminadas": self.total_indeterminadas,
            "rastreando": len(self._abertas),
            "por_classe": dict(self.por_classe),
        }
