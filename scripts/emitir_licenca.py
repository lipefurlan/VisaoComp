"""Emissor de licencas Ed25519 (§16). Roda no lado do FORNECEDOR.

A chave privada fica em `.keys/` (gitignored) e nunca entra no repositorio nem no cliente.
O cliente recebe apenas a chave publica (no `.env`) e o arquivo `.lic`.

    python scripts/emitir_licenca.py --gerar-chaves --saida .keys/
    python scripts/emitir_licenca.py --empresa demo --plano completo --dias 365
"""

from __future__ import annotations

import argparse
import base64
import json
import sys
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path

import jwt
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

RAIZ = Path(__file__).resolve().parents[1]
PADRAO_KEYS = RAIZ / ".keys"


def gerar_chaves(saida: Path) -> None:
    saida.mkdir(parents=True, exist_ok=True)
    privada_pem = saida / "licenca_ed25519.pem"
    if privada_pem.exists():
        sys.exit(f"ERRO: {privada_pem} ja existe. Reemitir com a mesma chave ou apagar a mao.")

    privada = Ed25519PrivateKey.generate()
    privada_pem.write_bytes(
        privada.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=serialization.NoEncryption(),
        )
    )
    publica_b64 = base64.b64encode(
        privada.public_key().public_bytes(
            encoding=serialization.Encoding.Raw,
            format=serialization.PublicFormat.Raw,
        )
    ).decode()
    (saida / "licenca_ed25519.pub.b64").write_text(publica_b64, encoding="utf-8")

    print(f"Chave privada: {privada_pem}  (NUNCA versionar / NUNCA enviar ao cliente)")
    print("Cole no .env do cliente:")
    print(f"LICENSE_PUBLIC_KEY={publica_b64}")


def emitir(privada_pem: Path, empresa: str, plano: str, dias: int, **limites) -> str:
    if not privada_pem.exists():
        sys.exit(f"ERRO: chave privada nao encontrada em {privada_pem}. Rode --gerar-chaves.")
    privada = serialization.load_pem_private_key(privada_pem.read_bytes(), password=None)

    agora = datetime.now(UTC)
    payload = {
        "empresa": empresa,
        "plano": plano,
        "jti": uuid.uuid4().hex,
        "iat": int(agora.timestamp()),
        "exp": int((agora + timedelta(days=dias)).timestamp()),
        "modulos": {},
        "max_cameras": limites.get("max_cameras"),
        "max_projetos": limites.get("max_projetos"),
    }
    return jwt.encode(payload, privada, algorithm="EdDSA")


def main() -> None:
    p = argparse.ArgumentParser(description="Emite licencas assinadas Ed25519.")
    p.add_argument("--gerar-chaves", action="store_true", help="gera o par Ed25519 do fornecedor")
    p.add_argument("--saida", type=Path, default=PADRAO_KEYS, help="pasta das chaves")
    p.add_argument("--empresa", help="slug da empresa cliente")
    p.add_argument("--plano", default="completo")
    p.add_argument("--dias", type=int, default=365)
    p.add_argument("--max-cameras", type=int, default=None)
    p.add_argument("--max-projetos", type=int, default=None)
    p.add_argument("--arquivo", type=Path, default=None, help="onde gravar o .lic")
    args = p.parse_args()

    if args.gerar_chaves:
        gerar_chaves(args.saida)
        return

    if not args.empresa:
        p.error("--empresa e obrigatorio (ou use --gerar-chaves)")

    chave = emitir(
        args.saida / "licenca_ed25519.pem",
        args.empresa,
        args.plano,
        args.dias,
        max_cameras=args.max_cameras,
        max_projetos=args.max_projetos,
    )
    destino = args.arquivo or (args.saida / f"{args.empresa}.lic")
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(chave, encoding="utf-8")

    payload = jwt.decode(chave, options={"verify_signature": False})
    print(f"Licenca gravada em {destino}")
    print(json.dumps(payload, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
