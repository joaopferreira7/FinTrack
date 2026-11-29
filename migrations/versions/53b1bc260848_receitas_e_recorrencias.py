"""receitas e recorrencias

- receitas: entradas de dinheiro, base do saldo mensal no dashboard;
- recorrencias: lançamentos mensais (gasto ou receita), gerados sob demanda;
- gastos.recorrencia_id + UNIQUE(recorrencia_id, data) nas duas tabelas:
  um mês nunca é lançado duas vezes pela mesma recorrência.

Tabelas novas e coluna nula: nenhum dado existente precisa de backfill.

Revision ID: 53b1bc260848
Revises: b7c4e1a9d2f3
Create Date: 2026-11-29 02:15:48.263216

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '53b1bc260848'
down_revision = 'b7c4e1a9d2f3'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table('recorrencias',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('usuario_id', sa.Integer(), nullable=False),
    sa.Column('tipo', sa.String(length=10), nullable=False),
    sa.Column('descricao', sa.String(length=200), nullable=False),
    sa.Column('valor', sa.Numeric(precision=12, scale=2), nullable=False),
    sa.Column('categoria_id', sa.Integer(), nullable=True),
    sa.Column('dia', sa.SmallInteger(), nullable=False),
    sa.Column('inicio', sa.Date(), nullable=False),
    sa.Column('ativo', sa.Boolean(), nullable=False),
    sa.Column('ultima_geracao', sa.Date(), nullable=True),
    sa.Column('criado_em', sa.DateTime(), nullable=False),
    sa.CheckConstraint("tipo IN ('gasto', 'receita')", name='ck_recorrencia_tipo'),
    sa.CheckConstraint('dia BETWEEN 1 AND 31', name='ck_recorrencia_dia'),
    sa.CheckConstraint('valor > 0', name='ck_recorrencia_valor_positivo'),
    sa.ForeignKeyConstraint(['categoria_id'], ['categorias.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['usuario_id'], ['usuarios.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id')
    )
    with op.batch_alter_table('recorrencias', schema=None) as batch_op:
        batch_op.create_index('idx_recorrencia_usuario', ['usuario_id', 'ativo'], unique=False)

    op.create_table('receitas',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('usuario_id', sa.Integer(), nullable=False),
    sa.Column('descricao', sa.String(length=200), nullable=False),
    sa.Column('valor', sa.Numeric(precision=12, scale=2), nullable=False),
    sa.Column('data', sa.Date(), nullable=False),
    sa.Column('recorrencia_id', sa.Integer(), nullable=True),
    sa.Column('criado_em', sa.DateTime(), nullable=False),
    sa.CheckConstraint('valor > 0', name='ck_receita_valor_positivo'),
    sa.ForeignKeyConstraint(['recorrencia_id'], ['recorrencias.id'], ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['usuario_id'], ['usuarios.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('recorrencia_id', 'data', name='uq_receita_recorrencia_data')
    )
    with op.batch_alter_table('receitas', schema=None) as batch_op:
        batch_op.create_index('idx_receita_usuario_data', ['usuario_id', 'data'], unique=False)

    with op.batch_alter_table('gastos', schema=None) as batch_op:
        batch_op.add_column(sa.Column('recorrencia_id', sa.Integer(), nullable=True))
        batch_op.create_unique_constraint('uq_gasto_recorrencia_data', ['recorrencia_id', 'data'])
        batch_op.create_foreign_key('fk_gastos_recorrencia_id', 'recorrencias', ['recorrencia_id'], ['id'], ondelete='SET NULL')



def downgrade():
    with op.batch_alter_table('gastos', schema=None) as batch_op:
        batch_op.drop_constraint('fk_gastos_recorrencia_id', type_='foreignkey')
        batch_op.drop_constraint('uq_gasto_recorrencia_data', type_='unique')
        batch_op.drop_column('recorrencia_id')

    with op.batch_alter_table('receitas', schema=None) as batch_op:
        batch_op.drop_index('idx_receita_usuario_data')

    op.drop_table('receitas')
    with op.batch_alter_table('recorrencias', schema=None) as batch_op:
        batch_op.drop_index('idx_recorrencia_usuario')

    op.drop_table('recorrencias')
