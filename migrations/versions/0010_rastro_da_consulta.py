"""Registro das consultas: identificador do rastro no Langfuse

Revisão: 0010
Anterior: 0009
"""
from alembic import op
import sqlalchemy as sa


revision = '0010'
down_revision = '0009'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column('consulta_registro', sa.Column('rastro_id', sa.String(length=64), nullable=True))


def downgrade() -> None:
    op.drop_column('consulta_registro', 'rastro_id')
