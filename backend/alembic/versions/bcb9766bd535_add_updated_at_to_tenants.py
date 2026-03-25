"""add updated_at to tenants

Revision ID: bcb9766bd535
Revises: fix_01_auth
Create Date: 2026-03-23 13:45:15.971209

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'bcb9766bd535'
down_revision: Union[str, None] = 'fix_01_auth'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('tenants', sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=True))


def downgrade() -> None:
    op.drop_column('tenants', 'updated_at')
