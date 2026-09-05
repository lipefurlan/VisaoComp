"""Modelos ORM. Importar tudo aqui para o Alembic enxergar o metadata completo."""

from app.models.base import Base
from app.models.empresa import Empresa
from app.models.licenca import Licenca
from app.models.linha import Linha
from app.models.usuario import Perfil, Usuario

__all__ = ["Base", "Empresa", "Licenca", "Linha", "Perfil", "Usuario"]
