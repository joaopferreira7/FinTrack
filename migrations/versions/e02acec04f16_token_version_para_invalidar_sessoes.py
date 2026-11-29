"""token_version para invalidar sessoes

Acrescenta usuarios.token_version — a geração das credenciais do usuário,
levada dentro do JWT e conferida a cada requisição. Incrementá-la derruba
todos os tokens já emitidos (é o que o reset de senha faz).

server_default='1' preenche as linhas existentes; ninguém precisa de
backfill manual, mas os tokens em circulação não têm o claim e serão
recusados — os usuários logados farão login de novo uma única vez.

Revision ID: e02acec04f16
Revises: 9a16d5d4f9a8
Create Date: 2026-08-28 16:46:13.472490

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'e02acec04f16'
down_revision = '9a16d5d4f9a8'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('usuarios', schema=None) as batch_op:
        batch_op.add_column(
            sa.Column('token_version', sa.Integer(), server_default='1', nullable=False)
        )


def downgrade():
    with op.batch_alter_table('usuarios', schema=None) as batch_op:
        batch_op.drop_column('token_version')
