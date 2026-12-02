from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import JSON, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, CriadoEmMixin

if TYPE_CHECKING:
    from app.models.classe import Classe
    from app.models.imagem import Imagem
    from app.models.sessao import SessaoCaptura


class Projeto(Base, CriadoEmMixin):
    """Uma linha de inspecao: suas classes, imagens, datasets e modelos (§6.1)."""

    __tablename__ = "projetos"
    __table_args__ = (UniqueConstraint("empresa_id", "slug", name="uq_projeto_slug"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    empresa_id: Mapped[int] = mapped_column(ForeignKey("empresas.id"), nullable=False, index=True)
    nome: Mapped[str] = mapped_column(String(120), nullable=False)
    slug: Mapped[str] = mapped_column(String(60), nullable=False)
    descricao: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Inferencia: substituidos por `conf_sugerida` do modelo ativo quando existir.
    conf_padrao: Mapped[float] = mapped_column(Float, default=0.50, nullable=False)
    # Alimenta o ByteTrack; invariante do §7: conf_tracker <= conf_operacao.
    conf_tracker: Mapped[float] = mapped_column(Float, default=0.10, nullable=False)
    frames_confirmacao: Mapped[int] = mapped_column(Integer, default=5, nullable=False)
    t_confirmacao_ms: Mapped[int] = mapped_column(Integer, default=200, nullable=False)
    fracao_nc_min: Mapped[float] = mapped_column(Float, default=0.40, nullable=False)
    t_esquece_ms: Mapped[int] = mapped_column(Integer, default=1000, nullable=False)

    amostragem_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    config_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    modelo_ativo_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    label_studio_project_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # Janela da ponte do QR fixo (`/api/ponte`). Enquanto `agora < ponte_aberta_ate`,
    # quem escaneia o QR impresso no slide recebe um convite novo deste projeto.
    # Vazio = fechada. Fica no banco, e nao em memoria, para sobreviver a um
    # reinicio da API no meio da banca sem fechar a demonstracao sozinha.
    ponte_aberta_ate: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    classes: Mapped[list[Classe]] = relationship(
        back_populates="projeto", cascade="all, delete-orphan", order_by="Classe.class_id"
    )
    sessoes: Mapped[list[SessaoCaptura]] = relationship(
        back_populates="projeto", cascade="all, delete-orphan"
    )
    imagens: Mapped[list[Imagem]] = relationship(
        back_populates="projeto", cascade="all, delete-orphan"
    )

    @property
    def guardar_original(self) -> bool:
        """Padrao `true` para upload/import; `false` para capturas do rig (§6.2)."""
        return bool(self.config_json.get("guardar_original", True))
