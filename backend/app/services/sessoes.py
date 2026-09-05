"""Inferencia de sessoes de captura por intervalo de tempo (§6.2).

Um export do Label Studio nao traz sessoes: traz 108 arquivos soltos. Mas o split
por sessao (§6.4) e o que separa um mAP honesto de um contaminado, entao a
plataforma precisa reconstruir os blocos de captura a partir do unico sinal que
sobrou - o carimbo de tempo no nome do arquivo.

O corte de 3 minutos e a heuristica do plano. Ela nao inventa cenas diferentes: os
blocos que ela encontra sao editaveis depois, e o painel de rigor avisa quando
varios blocos parecem ser a MESMA cena (mesmo dia, mesma camera, mesmo local).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta

GAP_PADRAO = timedelta(minutes=3)


@dataclass
class Bloco:
    numero: int
    inicio: datetime
    fim: datetime
    arquivos: list[str] = field(default_factory=list)

    @property
    def nome(self) -> str:
        return f"bloco {self.numero} ({self.inicio:%H:%M}–{self.fim:%H:%M})"

    @property
    def duracao(self) -> timedelta:
        return self.fim - self.inicio


def inferir_blocos(
    carimbados: list[tuple[str, datetime]], *, gap: timedelta = GAP_PADRAO
) -> list[Bloco]:
    """Agrupa (arquivo, carimbo) em blocos separados por um intervalo maior que `gap`.

    Os arquivos SEM carimbo nao entram aqui - quem chama decide o que fazer com
    eles (no import, viram um bloco "sem data" proprio).
    """
    if not carimbados:
        return []

    ordenados = sorted(carimbados, key=lambda par: par[1])
    blocos: list[Bloco] = []
    atual: Bloco | None = None
    anterior: datetime | None = None

    for arquivo, quando in ordenados:
        if atual is None or (anterior is not None and quando - anterior > gap):
            atual = Bloco(numero=len(blocos) + 1, inicio=quando, fim=quando)
            blocos.append(atual)
        atual.fim = quando
        atual.arquivos.append(arquivo)
        anterior = quando

    return blocos
