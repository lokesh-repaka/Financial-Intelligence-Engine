"""create drift reports table

Revision ID: d7e8f1234567
Revises: d6363d5f3e85
Create Date: 2026-03-22 11:30:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = 'd7e8f1234567'
down_revision = 'd5206de8bdfb'
branch_labels = None
depends_on = None

def upgrade():
    op.create_table(
        'drift_reports',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('tenant_id', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('report_date', sa.DateTime(), nullable=True),
        sa.Column('overall_drift_detected', sa.Boolean(), nullable=True),
        sa.Column('drifted_features', sa.JSON(), nullable=True),
        sa.Column('feature_drift_scores', sa.JSON(), nullable=True),
        sa.Column('prediction_drift_score', sa.Float(), nullable=True),
        sa.Column('report_path', sa.String(), nullable=True),
        sa.Column('recommendation', sa.String(), nullable=True),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_drift_reports_id'), 'drift_reports', ['id'], unique=False)
    op.create_index(op.f('ix_drift_reports_tenant_id'), 'drift_reports', ['tenant_id'], unique=False)

def downgrade():
    op.drop_index(op.f('ix_drift_reports_tenant_id'), table_name='drift_reports')
    op.drop_index(op.f('ix_drift_reports_id'), table_name='drift_reports')
    op.drop_table('drift_reports')
