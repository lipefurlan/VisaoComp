"""projetos.ponte_aberta_ate: janela do QR fixo da apresentacao

Revision ID: d4a8e2b7c913
Revises: 9b2f6c1d4e7a
Create Date: 2026-12-01 23:00:00.000000
"""
from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = 'd4a8e2b7c913'
down_revision: str | None = '9b2f6c1d4e7a'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table('projetos', schema=None) as batch_op:
        batch_op.add_column(
            sa.Column('ponte_aberta_ate', sa.DateTime(timezone=True), nullable=True)
        )


def downgrade() -> None:
    with op.batch_alter_table('projetos', schema=None) as batch_op:
        batch_op.drop_column('ponte_aberta_ate')
