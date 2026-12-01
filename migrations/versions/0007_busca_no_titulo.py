"""Busca textual no título dos documentos

Revisão: 0007
Anterior: 0006
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = '0007'
down_revision = '0006'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        'documento_texto',
        sa.Column('busca_titulo', postgresql.TSVECTOR(),
                  sa.Computed("to_tsvector('portuguese', titulo)", persisted=True), nullable=False),
    )
    op.create_index('ix_documento_texto_busca_titulo', 'documento_texto', ['busca_titulo'], unique=False,
                    postgresql_using='gin')


def downgrade() -> None:
    op.drop_index('ix_documento_texto_busca_titulo', table_name='documento_texto', postgresql_using='gin')
    op.drop_column('documento_texto', 'busca_titulo')
