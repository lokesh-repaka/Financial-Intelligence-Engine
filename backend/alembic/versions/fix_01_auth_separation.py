"""fix_01_auth_separation

Revision ID: fix_01_auth
Revises: f26_feedback
Create Date: 2026-03-22 14:30:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = 'fix_01_auth'
down_revision: Union[str, None] = 'f26_feedback'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Create admins table
    op.create_table('admins',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('username', sa.String(length=100), nullable=False),
        sa.Column('email', sa.String(length=255), nullable=False),
        sa.Column('password_hash', sa.String(length=255), nullable=False),
        sa.Column('is_active', sa.Boolean(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=True),
        sa.Column('last_login', sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('email'),
        sa.UniqueConstraint('username')
    )

    # 2. Add columns to tenants table
    op.add_column('tenants', sa.Column('display_name', sa.String(length=255), nullable=True))
    op.add_column('tenants', sa.Column('status', sa.String(length=20), server_default='active', nullable=True))
    op.add_column('tenants', sa.Column('created_by', sa.UUID(), nullable=True))
    op.add_column('tenants', sa.Column('last_active', sa.DateTime(timezone=True), nullable=True))
    
    # 3. Add foreign key constraint to tenants
    op.create_foreign_key('fk_tenants_created_by_admins', 'tenants', 'admins', ['created_by'], ['id'])


def downgrade() -> None:
    # 1. Drop foreign key
    op.drop_constraint('fk_tenants_created_by_admins', 'tenants', type_='foreignkey')
    
    # 2. Drop columns from tenants
    op.drop_column('tenants', 'last_active')
    op.drop_column('tenants', 'created_by')
    op.drop_column('tenants', 'status')
    op.drop_column('tenants', 'display_name')
    
    # 3. Drop admins table
    op.drop_table('admins')
