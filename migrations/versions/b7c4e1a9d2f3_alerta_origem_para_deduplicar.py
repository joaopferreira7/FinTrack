"""alerta guarda origem (categoria, mes, ano) para deduplicar

Cada gasto lançado com a categoria acima de 80% do limite criava um
alerta novo e idêntico. Com a origem gravada, GastoService emite no
máximo um alerta por (categoria, mês, nível).

Colunas nulas: alertas antigos não têm a origem e simplesmente não
participam da deduplicação.

Revision ID: b7c4e1a9d2f3
Revises: e02acec04f16
Create Date: 2026-11-29 02:10:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'b7c4e1a9d2f3'
down_revision = 'e02acec04f16'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('alertas', schema=None) as batch_op:
        batch_op.add_column(sa.Column('categoria_id', sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column('mes', sa.SmallInteger(), nullable=True))
        batch_op.add_column(sa.Column('ano', sa.SmallInteger(), nullable=True))
        batch_op.create_foreign_key(
            'fk_alertas_categoria_id', 'categorias', ['categoria_id'], ['id'], ondelete='CASCADE'
        )
        batch_op.create_index(
            'idx_alerta_origem', ['usuario_id', 'categoria_id', 'ano', 'mes'], unique=False
        )


def downgrade():
    with op.batch_alter_table('alertas', schema=None) as batch_op:
        batch_op.drop_index('idx_alerta_origem')
        batch_op.drop_constraint('fk_alertas_categoria_id', type_='foreignkey')
        batch_op.drop_column('ano')
        batch_op.drop_column('mes')
        batch_op.drop_column('categoria_id')
