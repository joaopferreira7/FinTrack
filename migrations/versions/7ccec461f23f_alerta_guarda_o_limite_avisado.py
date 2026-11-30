"""alerta guarda o limite avisado

A deduplicação era por (categoria, mês, nível): depois de um alerta, subir o
limite deixava a categoria muda até o mês seguinte. Com o limite gravado, um
limite novo volta a avisar.

Coluna nula: alertas antigos não têm o valor e continuam valendo para
qualquer limite, para não se repetirem.

Revision ID: 7ccec461f23f
Revises: 53b1bc260848
Create Date: 2026-11-29 20:54:44.139716

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '7ccec461f23f'
down_revision = '53b1bc260848'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('alertas', schema=None) as batch_op:
        batch_op.add_column(sa.Column('limite', sa.Numeric(precision=12, scale=2), nullable=True))


def downgrade():
    with op.batch_alter_table('alertas', schema=None) as batch_op:
        batch_op.drop_column('limite')
