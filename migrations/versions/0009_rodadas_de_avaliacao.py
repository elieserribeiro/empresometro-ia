"""Rodadas de avaliação: resultado resumido de cada execução

Revisão: 0009
Anterior: 0008
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = '0009'
down_revision = '0008'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        'avaliacao_rodada',
        sa.Column('id', sa.BigInteger(), sa.Identity(), primary_key=True),
        sa.Column('criado_em', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('tipo', sa.String(length=20), nullable=False),
        sa.Column('modelo', sa.String(length=80), nullable=True),
        sa.Column('juiz', sa.String(length=80), nullable=True),
        sa.Column('casos', sa.Integer(), nullable=False),
        sa.Column('resumo', postgresql.JSONB(), nullable=False),
    )
    op.create_index('ix_avaliacao_rodada_tipo_criado_em', 'avaliacao_rodada', ['tipo', 'criado_em'], unique=False)


def downgrade() -> None:
    op.drop_index('ix_avaliacao_rodada_tipo_criado_em', table_name='avaliacao_rodada')
    op.drop_table('avaliacao_rodada')
