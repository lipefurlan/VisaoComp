"""Seed do ambiente de demonstracao (§13). Idempotente: pode rodar quantas vezes quiser.

python -m app.seed --demo
python -m app.seed --demo --licenca ../.keys/demo.lic
"""

from __future__ import annotations

import argparse
import secrets
import string
from datetime import UTC, datetime
from pathlib import Path

import jwt
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import obter_config
from app.core.security import gerar_hash_senha
from app.db import SessionLocal
from app.models.base import agora_utc
from app.models.empresa import Empresa
from app.models.licenca import Licenca
from app.models.linha import Linha
from app.models.usuario import Perfil, Usuario

# So letras e digitos: a senha sorteada e lida no terminal e digitada no celular.
ALFANUMERICO = string.ascii_letters + string.digits

# Sem senha no codigo: cada uma vem do .env (SENHA_DEMO_*) ou e sorteada na hora.
USUARIOS_DEMO = [
    ("Administrador", "admin@demo.com.br", Perfil.admin, "SENHA_DEMO_ADMIN"),
    (
        "Supervisor de Qualidade",
        "supervisor@demo.com.br",
        Perfil.supervisor,
        "SENHA_DEMO_SUPERVISOR",
    ),
    ("Operador de Linha", "operador@demo.com.br", Perfil.operador, "SENHA_DEMO_OPERADOR"),
]

TURNOS_PADRAO = [
    {"nome": "1o turno", "inicio": "06:00", "fim": "14:00"},
    {"nome": "2o turno", "inicio": "14:00", "fim": "22:00"},
    {"nome": "3o turno", "inicio": "22:00", "fim": "06:00"},
]


def semear_empresa(sessao: Session) -> Empresa:
    empresa = sessao.scalars(select(Empresa).where(Empresa.slug == "demo")).first()
    if empresa is None:
        empresa = Empresa(nome="Empresa Demo", slug="demo")
        sessao.add(empresa)
        sessao.flush()
        print(f"  + empresa 'demo' (id={empresa.id})")
    return empresa


def semear_usuarios(sessao: Session, empresa: Empresa) -> None:
    cfg = obter_config()
    for nome, email, perfil, campo in USUARIOS_DEMO:
        if sessao.scalars(select(Usuario).where(Usuario.email == email)).first():
            continue
        senha = getattr(cfg, campo)
        if senha:
            aviso = f"senha do .env ({campo})"
        else:
            senha = "".join(secrets.choice(ALFANUMERICO) for _ in range(12))
            aviso = f"senha sorteada: {senha} - anote, ela nao aparece de novo"
        sessao.add(
            Usuario(
                empresa_id=empresa.id,
                nome=nome,
                email=email,
                senha_hash=gerar_hash_senha(senha),
                perfil=perfil,
            )
        )
        print(f"  + usuario {email} ({aviso})")


def semear_linha(sessao: Session, empresa: Empresa) -> None:
    if sessao.scalars(select(Linha).where(Linha.empresa_id == empresa.id)).first():
        return
    sessao.add(
        Linha(
            empresa_id=empresa.id,
            nome="Linha 1",
            turnos_json=TURNOS_PADRAO,
            meta_latencia_ms=500,
        )
    )
    print("  + linha 'Linha 1' com 3 turnos")


def instalar_licenca(sessao: Session, empresa: Empresa, arquivo: Path) -> None:
    if not arquivo.exists():
        print(
            f"  ! licenca nao encontrada em {arquivo}\n"
            "    Emita com: python scripts/emitir_licenca.py --gerar-chaves --saida .keys/\n"
            "               python scripts/emitir_licenca.py --empresa demo --dias 365\n"
            "    Sem licenca valida o login e bloqueado (§16)."
        )
        return

    chave = arquivo.read_text(encoding="utf-8").strip()
    dados = jwt.decode(chave, options={"verify_signature": False})
    if sessao.scalars(select(Licenca).where(Licenca.jti == dados["jti"])).first():
        return

    sessao.add(
        Licenca(
            empresa_id=empresa.id,
            chave=chave,
            jti=dados["jti"],
            plano=dados.get("plano", "completo"),
            modulos_json=dados.get("modulos", {}),
            max_cameras=dados.get("max_cameras"),
            max_projetos=dados.get("max_projetos"),
            emitida_em=datetime.fromtimestamp(dados["iat"], tz=UTC),
            expira_em=datetime.fromtimestamp(dados["exp"], tz=UTC),
        )
    )
    print(f"  + licenca {dados['jti'][:8]}... valida ate {dados['exp']}")


def main() -> None:
    p = argparse.ArgumentParser(description="Popula o banco com o ambiente de demonstracao.")
    p.add_argument("--demo", action="store_true", help="cria empresa, usuarios e linha demo")
    p.add_argument(
        "--licenca",
        type=Path,
        default=Path(__file__).resolve().parents[2] / ".keys" / "demo.lic",
        help="arquivo .lic a instalar",
    )
    args = p.parse_args()
    if not args.demo:
        p.error("use --demo")

    print(f"Semeando ({agora_utc():%d/%m/%Y %H:%M} UTC):")
    with SessionLocal() as sessao:
        empresa = semear_empresa(sessao)
        semear_usuarios(sessao, empresa)
        semear_linha(sessao, empresa)
        instalar_licenca(sessao, empresa, args.licenca)
        sessao.commit()
    print("Seed concluido.")


if __name__ == "__main__":
    main()
