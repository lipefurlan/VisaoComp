"""Modelos ORM. Importar tudo aqui para o Alembic enxergar o metadata completo."""

from app.models.base import Base
from app.models.classe import Classe
from app.models.dataset import Dataset, DatasetImagem, ModoSplit, Particao
from app.models.empresa import Empresa
from app.models.imagem import Anotacao, Imagem, OrigemAnotacao, StatusImagem
from app.models.licenca import Licenca
from app.models.linha import Linha
from app.models.projeto import Projeto
from app.models.sessao import OrigemSessao, SessaoCaptura
from app.models.treino import OrigemTreino, StatusTreino, Treino, TreinoEpoca
from app.models.usuario import Perfil, Usuario

__all__ = [
    "Anotacao",
    "Base",
    "Classe",
    "Dataset",
    "DatasetImagem",
    "Empresa",
    "Imagem",
    "Licenca",
    "Linha",
    "OrigemAnotacao",
    "ModoSplit",
    "OrigemSessao",
    "Particao",
    "Perfil",
    "Projeto",
    "OrigemTreino",
    "SessaoCaptura",
    "StatusTreino",
    "Treino",
    "TreinoEpoca",
    "StatusImagem",
    "Usuario",
]
