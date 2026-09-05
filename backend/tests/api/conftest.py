"""Infra dos testes de API: SQLite em memoria e licenca de teste (§17)."""

from __future__ import annotations

import base64
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta

import jwt
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.config import obter_config
from app.core.security import gerar_hash_senha
from app.db import obter_sessao
from app.main import app
from app.models import Base, Empresa, Licenca, Perfil, Usuario


@pytest.fixture
def sessao() -> Iterator[Session]:
    """Banco em memoria por teste. StaticPool mantem a mesma conexao entre threads."""
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )
    Base.metadata.create_all(engine)
    Fabrica = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False, future=True)
    with Fabrica() as s:
        yield s
    Base.metadata.drop_all(engine)


@pytest.fixture
def chave_fornecedor(monkeypatch) -> Ed25519PrivateKey:
    """Gera um par e aponta a config do app para a publica correspondente."""
    privada = Ed25519PrivateKey.generate()
    publica_b64 = base64.b64encode(
        privada.public_key().public_bytes(
            encoding=serialization.Encoding.Raw, format=serialization.PublicFormat.Raw
        )
    ).decode()
    monkeypatch.setattr(obter_config(), "LICENSE_PUBLIC_KEY", publica_b64)
    return privada


def assinar_licenca(privada: Ed25519PrivateKey, *, dias: int = 365, jti: str = "t-1") -> str:
    agora = datetime.now(UTC)
    return jwt.encode(
        {
            "empresa": "demo",
            "plano": "completo",
            "jti": jti,
            "iat": int(agora.timestamp()),
            "exp": int((agora + timedelta(days=dias)).timestamp()),
        },
        privada,
        algorithm="EdDSA",
    )


@pytest.fixture
def empresa(sessao: Session) -> Empresa:
    e = Empresa(nome="Empresa Demo", slug="demo")
    sessao.add(e)
    sessao.commit()
    return e


@pytest.fixture
def criar_usuario(sessao: Session, empresa: Empresa):
    def _criar(
        email: str = "admin@demo.com.br",
        senha: str = "segredo123",
        perfil: Perfil = Perfil.admin,
        ativo: bool = True,
        empresa_alvo: Empresa | None = None,
    ) -> Usuario:
        u = Usuario(
            empresa_id=(empresa_alvo or empresa).id,
            nome="Fulano",
            email=email,
            senha_hash=gerar_hash_senha(senha),
            perfil=perfil,
            ativo=ativo,
        )
        sessao.add(u)
        sessao.commit()
        return u

    return _criar


@pytest.fixture
def instalar_licenca(sessao: Session, empresa: Empresa):
    def _instalar(chave: str, *, jti: str = "t-1") -> Licenca:
        dados = jwt.decode(chave, options={"verify_signature": False})
        registro = Licenca(
            empresa_id=empresa.id,
            chave=chave,
            jti=jti,
            plano=dados.get("plano", "completo"),
            emitida_em=datetime.fromtimestamp(dados["iat"], tz=UTC),
            expira_em=datetime.fromtimestamp(dados["exp"], tz=UTC),
        )
        sessao.add(registro)
        sessao.commit()
        return registro

    return _instalar


@pytest.fixture
def cliente(sessao: Session) -> Iterator[TestClient]:
    app.dependency_overrides[obter_sessao] = lambda: sessao
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()
