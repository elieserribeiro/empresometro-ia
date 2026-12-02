"""Registro das perguntas feitas à plataforma

Revisão: 0008
Anterior: 0007
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = '0008'
down_revision = '0007'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        'consulta_registro',
        sa.Column('id', sa.BigInteger(), sa.Identity(), primary_key=True),
        sa.Column('criado_em', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('origem', sa.String(length=20), nullable=False),
        sa.Column('pergunta', sa.Text(), nullable=False),
        sa.Column('perguntas_anteriores', sa.Integer(), server_default='0', nullable=False),
        sa.Column('titulo', sa.String(length=300), nullable=True),
        sa.Column('tipo', sa.String(length=20), nullable=True),
        sa.Column('cd_cvm', sa.Integer(), nullable=True),
        sa.Column('companhia', sa.String(length=200), nullable=True),
        sa.Column('consulta_documental', sa.Text(), nullable=True),
        sa.Column('bloqueada', sa.Boolean(), server_default=sa.text('false'), nullable=False),
        sa.Column('erro', sa.Text(), nullable=True),
        sa.Column('analise', sa.Text(), nullable=True),
        sa.Column('alertas', postgresql.JSONB(), nullable=True),
        sa.Column('fontes', postgresql.JSONB(), nullable=True),
        sa.Column('auditoria_aprovada', sa.Boolean(), nullable=True),
        sa.Column('tentativas', sa.Integer(), nullable=True),
        sa.Column('ressalvas', postgresql.JSONB(), nullable=True),
        sa.Column('modelo', sa.String(length=80), nullable=True),
        sa.Column('chamadas', sa.Integer(), nullable=True),
        sa.Column('tokens_entrada', sa.Integer(), nullable=True),
        sa.Column('tokens_saida', sa.Integer(), nullable=True),
        sa.Column('segundos', sa.Numeric(8, 2), nullable=True),
        sa.Column('custo_usd', sa.Numeric(12, 6), nullable=True),
    )
    op.create_index('ix_consulta_registro_criado_em', 'consulta_registro', ['criado_em'], unique=False)


def downgrade() -> None:
    op.drop_index('ix_consulta_registro_criado_em', table_name='consulta_registro')
    op.drop_table('consulta_registro')
