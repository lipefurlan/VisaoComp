from __future__ import annotations

import enum
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, Enum, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, CriadoEmMixin

if TYPE_CHECKING:
    from app.models.imagem import Imagem
    from app.models.projeto import Projeto


class OrigemSessao(enum.StrEnum):
    upload = "upload"
    webcam = "webcam"
    import_ = "import"
    inspecao = "inspecao"


class SessaoCaptura(Base, CriadoEmMixin):
    """Entidade de primeira classe (§6.2): o split por sessao depende dela.

    "Sessoes distintas" para o gate do split sao agrupadas por (dia, camera, local) -
    e essa contagem, nao a bruta, que responde "ha mais de uma cena aqui?".
    """

    __tablename__ = "sessoes_captura"

    id: Mapped[int] = mapped_column(primary_key=True)
    projeto_id: Mapped[int] = mapped_column(ForeignKey("projetos.id"), nullable=False, index=True)
    nome: Mapped[str] = mapped_column(String(120), nullable=False)
    origem: Mapped[OrigemSessao] = mapped_column(
        Enum(OrigemSessao, native_enum=False, length=20), nullable=False
    )
    local: Mapped[str | None] = mapped_column(String(120), nullable=True)
    iluminacao: Mapped[str | None] = mapped_column(String(120), nullable=True)
    camera_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    sessao_inspecao_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    capturado_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    observacao: Mapped[str | None] = mapped_column(Text, nullable=True)

    projeto: Mapped[Projeto] = relationship(back_populates="sessoes")
    imagens: Mapped[list[Imagem]] = relationship(back_populates="sessao")

    @property
    def chave_cena(self) -> tuple:
        """(dia, camera, local) - duas sessoes com a mesma chave sao provavelmente
        a mesma cena, e o painel de rigor precisa avisar isso (§6.4)."""
        dia = self.capturado_em.date().isoformat() if self.capturado_em else None
        return (dia, self.camera_id, (self.local or "").strip().lower() or None)
