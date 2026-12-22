"""Operatör rolü, denetim kaydı ve eksik hat_yonleri -> hatlar ilişkisi."""
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = '0002'
down_revision = '0001'
branch_labels = None
depends_on = None

ROLLER = ((1, 'admin'), (2, 'user'), (3, 'operator'))


def upgrade():
    rol = sa.table('role', sa.column('role_id', sa.Integer), sa.column('role_name', sa.String))
    var = set(op.get_bind().scalars(sa.select(rol.c.role_id)))
    op.bulk_insert(rol, [{'role_id': i, 'role_name': ad} for i, ad in ROLLER if i not in var])

    op.create_table(
        'denetim_kayitlari',
        sa.Column('kayit_id', sa.Integer(), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=True),
        sa.Column('user_email', sa.String(length=150), nullable=False),
        sa.Column('islem', sa.String(length=20), nullable=False),
        sa.Column('varlik', sa.String(length=50), nullable=False),
        sa.Column('varlik_id', sa.Integer(), nullable=True),
        sa.Column('varlik_adi', sa.String(length=200), nullable=True),
        sa.Column('degisiklik', sa.JSON().with_variant(postgresql.JSONB(), 'postgresql'), nullable=True),
        sa.Column('created_at', sa.DateTime(), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.ForeignKeyConstraint(['user_id'], ['users.user_id'], name='denetim_kayitlari_user_id_fkey',
                                ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('kayit_id', name='denetim_kayitlari_pkey'))
    op.create_index('ix_denetim_kayitlari_tarih', 'denetim_kayitlari', ['created_at'])

    op.create_index('ix_hat_durak_durak_id', 'hat_durak', ['durak_id'], if_not_exists=True)
    fkler = sa.inspect(op.get_bind()).get_foreign_keys('hat_yonleri')
    if not any(fk['referred_table'] == 'hatlar' for fk in fkler):
        op.create_foreign_key('hat_yonleri_hat_id_fkey', 'hat_yonleri', 'hatlar', ['hat_id'], ['hat_id'],
                              ondelete='CASCADE')


def downgrade():
    op.drop_constraint('hat_yonleri_hat_id_fkey', 'hat_yonleri', type_='foreignkey')
    op.drop_index('ix_hat_durak_durak_id', 'hat_durak')
    op.drop_table('denetim_kayitlari')
    # Operatörler, panel yetkisi olmayan normal kullanıcıya döner
    op.execute("UPDATE users SET role_id = 2 WHERE role_id = 3")
    op.execute("DELETE FROM role WHERE role_id = 3")
