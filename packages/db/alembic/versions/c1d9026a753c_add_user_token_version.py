"""add user token_version

Revision ID: c1d9026a753c
Revises: 0f0506c2fb66
Create Date: 2026-07-13 15:20:00.000000
"""
from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa


revision: str = 'c1d9026a753c'
down_revision: str | None = '0f0506c2fb66'
branch_labels: Sequence[str] | None = None
depends_on: Sequence[str] | None = None


def upgrade() -> None:
    op.add_column('users', sa.Column('token_version', sa.Integer(), server_default='0', nullable=False))


def downgrade() -> None:
    op.drop_column('users', 'token_version')
