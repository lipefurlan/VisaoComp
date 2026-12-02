"""modelos.oculto: esconder um modelo sem apagar o historico

Revision ID: 9b2f6c1d4e7a
Revises: 74986a8d7ccf
Create Date: 2026-12-01 21:00:00.000000
"""
from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = '9b2f6c1d4e7a'
down_revision: str | None = '74986a8d7ccf'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table('modelos', schema=None) as batch_op:
        batch_op.add_column(
            sa.Column('oculto', sa.Boolean(), server_default=sa.text('0'), nullable=False)
        )


def downgrade() -> None:
    with op.batch_alter_table('modelos', schema=None) as batch_op:
        batch_op.drop_column('oculto')
