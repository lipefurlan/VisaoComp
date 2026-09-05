"""Ticket curto assinado para `<img>` e downloads (§8, §16).

Uma tag `<img>` nao manda cabecalho `Authorization`, e por isso a galeria e o
MJPEG da inspecao precisam de credencial na URL. O access token NUNCA vai ali:
ele dura 8 h, aparece no historico do navegador, no log do servidor e no
`Referer`. O ticket e o oposto disso - vive minutos, vale para um escopo so, e
nao serve para chamar a API.

    escopo "projeto:7"    -> arquivos sob storage/<empresa>/<projeto do id 7>
    escopo "inspecao:12"  -> o stream MJPEG daquela inspecao (F5)
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import time

from app.config import obter_config

SEGUNDOS_PADRAO = 15 * 60  # galeria; o stream da inspecao usa 60 s (§8)
SEPARADOR = "."


def _assinar(mensagem: str) -> str:
    assinatura = hmac.new(
        obter_config().SECRET_KEY.encode(), mensagem.encode(), hashlib.sha256
    ).digest()
    return base64.urlsafe_b64encode(assinatura).decode().rstrip("=")


def emitir(escopo: str, *, segundos: int = SEGUNDOS_PADRAO) -> str:
    """Devolve `<expira>.<assinatura>`. O escopo nao viaja: quem valida ja o conhece."""
    expira = int(time.time()) + segundos
    return f"{expira}{SEPARADOR}{_assinar(f'{escopo}{SEPARADOR}{expira}')}"


def verificar(ticket: str, escopo: str) -> bool:
    """Confere assinatura e validade em tempo constante."""
    try:
        texto_expira, assinatura = ticket.split(SEPARADOR, 1)
        expira = int(texto_expira)
    except (ValueError, AttributeError):
        return False

    if expira < time.time():
        return False
    return hmac.compare_digest(assinatura, _assinar(f"{escopo}{SEPARADOR}{expira}"))
