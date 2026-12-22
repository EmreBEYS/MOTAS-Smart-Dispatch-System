"""Temel şema (Faz 1-3 sonundaki veritabanı).

Migrasyonlardan önce kurulmuş veritabanlarında var olan tablolar atlanır; bu
yüzden `flask db upgrade` hem boş hem mevcut veritabanında güvenle çalışır.
"""
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = '0001'
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    denetci = sa.inspect(op.get_bind())
    mevcut = set(denetci.get_table_names())

    def tablo(ad, *ogeler):
        if ad not in mevcut:
            op.create_table(ad, *ogeler)

    def indeks(ad, tablo_adi, sutunlar):
        op.create_index(ad, tablo_adi, sutunlar, if_not_exists=True)

    if 'users' in mevcut and 'password_hash' not in {c['name'] for c in denetci.get_columns('users')}:
        raise RuntimeError('Önce şifreleri dönüştürün: python database/migrate_password_hash.py')

    tablo('duraklar',
    sa.Column('durak_id', sa.Integer(), nullable=False),
    sa.Column('durak_kodu', sa.String(length=20), nullable=False),
    sa.Column('durak_adi', sa.Text(), nullable=False),
    sa.Column('aktif', sa.Boolean(), server_default=sa.text('true'), nullable=True),
    sa.Column('latitude', sa.Numeric(precision=10, scale=7), nullable=True),
    sa.Column('longitude', sa.Numeric(precision=10, scale=7), nullable=True),
    sa.PrimaryKeyConstraint('durak_id', name=op.f('duraklar_pkey')),
    sa.UniqueConstraint('durak_kodu', name=op.f('duraklar_durak_kodu_key'))
    )
    indeks('ix_duraklar_konum', 'duraklar', ['latitude', 'longitude'])

    tablo('duyurular',
    sa.Column('duyuru_id', sa.Integer(), nullable=False),
    sa.Column('baslik', sa.String(length=150), nullable=False),
    sa.Column('aciklama', sa.Text(), nullable=False),
    sa.Column('gorsel_yolu', sa.String(length=255), nullable=True),
    sa.Column('yayin_durumu', sa.Boolean(), server_default=sa.text('true'), nullable=True),
    sa.Column('created_at', sa.DateTime(), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=True),
    sa.Column('video_yolu', sa.String(length=255), nullable=True),
    sa.PrimaryKeyConstraint('duyuru_id', name=op.f('duyurular_pkey'))
    )
    tablo('hatlar',
    sa.Column('hat_id', sa.Integer(), nullable=False),
    sa.Column('hat_kodu', sa.String(length=20), nullable=False),
    sa.Column('hat_adi', sa.Text(), nullable=False),
    sa.Column('aktif', sa.Boolean(), server_default=sa.text('true'), nullable=True),
    sa.PrimaryKeyConstraint('hat_id', name=op.f('hatlar_pkey')),
    sa.UniqueConstraint('hat_kodu', name=op.f('hatlar_hat_kodu_key'))
    )
    tablo('kayip_esya_basvurulari',
    sa.Column('basvuru_id', sa.Integer(), nullable=False),
    sa.Column('ad_soyad', sa.String(length=100), nullable=False),
    sa.Column('telefon', sa.String(length=20), nullable=False),
    sa.Column('email', sa.String(length=120), nullable=True),
    sa.Column('esya_turu', sa.String(length=100), nullable=False),
    sa.Column('hat_bilgisi', sa.String(length=100), nullable=True),
    sa.Column('kayip_tarihi', sa.Date(), nullable=True),
    sa.Column('aciklama', sa.Text(), nullable=False),
    sa.Column('durum', sa.String(length=30), server_default='Beklemede', nullable=True),
    sa.Column('created_at', sa.DateTime(), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=True),
    sa.PrimaryKeyConstraint('basvuru_id', name=op.f('kayip_esya_basvurulari_pkey'))
    )
    tablo('role',
    sa.Column('role_id', sa.Integer(), nullable=False),
    sa.Column('role_name', sa.String(length=20), nullable=False),
    sa.PrimaryKeyConstraint('role_id', name=op.f('role_pkey')),
    sa.UniqueConstraint('role_name', name=op.f('role_role_name_key'))
    )
    tablo('sikayet_talepler',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('ad_soyad', sa.String(length=120), nullable=False),
    sa.Column('email', sa.String(length=150), nullable=True),
    sa.Column('telefon', sa.String(length=30), nullable=True),
    sa.Column('basvuru_turu', sa.String(length=50), nullable=False),
    sa.Column('konu', sa.String(length=150), nullable=False),
    sa.Column('mesaj', sa.Text(), nullable=False),
    sa.Column('durum', sa.String(length=30), server_default='Beklemede', nullable=True),
    sa.Column('admin_notu', sa.Text(), nullable=True),
    sa.Column('created_at', sa.DateTime(), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=True),
    sa.PrimaryKeyConstraint('id', name=op.f('sikayet_talepler_pkey'))
    )
    tablo('hat_durak',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('hat_id', sa.Integer(), nullable=True),
    sa.Column('durak_id', sa.Integer(), nullable=True),
    sa.Column('durak_sirasi', sa.Integer(), nullable=True),
    sa.ForeignKeyConstraint(['durak_id'], ['duraklar.durak_id'], name=op.f('hat_durak_durak_id_fkey'), ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['hat_id'], ['hatlar.hat_id'], name=op.f('hat_durak_hat_id_fkey'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('hat_durak_pkey')),
    sa.UniqueConstraint('hat_id', 'durak_id', 'durak_sirasi', name=op.f('hat_durak_hat_id_durak_id_durak_sirasi_key'))
    )
    tablo('hat_yonleri',
    sa.Column('yon_id', sa.Integer(), nullable=False),
    sa.Column('hat_id', sa.Integer(), nullable=False),
    sa.Column('yon_tipi', sa.String(length=20), nullable=False),
    sa.Column('yon_basligi', sa.String(length=255), nullable=True),
    sa.Column('aktif', sa.Boolean(), server_default=sa.text('true'), nullable=True),
    sa.Column('guzergah', sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), 'postgresql'), nullable=True),
    sa.CheckConstraint("yon_tipi IN ('gidis', 'donus', 'ring')", name='hat_yonleri_yon_tipi_check'),
    sa.PrimaryKeyConstraint('yon_id', name=op.f('hat_yonleri_pkey')),
    sa.UniqueConstraint('hat_id', 'yon_tipi', name=op.f('hat_yonleri_hat_id_yon_tipi_key'))
    )
    tablo('seferler',
    sa.Column('sefer_id', sa.Integer(), nullable=False),
    sa.Column('hat_id', sa.Integer(), nullable=True),
    sa.Column('gun_tipi', sa.String(length=30), nullable=False),
    sa.Column('yon', sa.String(length=20), nullable=False),
    sa.Column('saat', sa.Time(), nullable=False),
    sa.ForeignKeyConstraint(['hat_id'], ['hatlar.hat_id'], name=op.f('seferler_hat_id_fkey'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('sefer_id', name=op.f('seferler_pkey')),
    sa.UniqueConstraint('hat_id', 'gun_tipi', 'yon', 'saat', name=op.f('seferler_hat_id_gun_tipi_yon_saat_key'))
    )
    tablo('soforler',
    sa.Column('sofor_id', sa.Integer(), nullable=False),
    sa.Column('ad', sa.String(length=50), nullable=False),
    sa.Column('soyad', sa.String(length=50), nullable=False),
    sa.Column('telefon', sa.String(length=20), nullable=True),
    sa.Column('ehliyet_no', sa.String(length=50), nullable=True),
    sa.Column('durum', sa.String(length=20), server_default='Aktif', nullable=True),
    sa.Column('hat_id', sa.Integer(), nullable=True),
    sa.Column('created_at', sa.DateTime(), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=True),
    sa.ForeignKeyConstraint(['hat_id'], ['hatlar.hat_id'], name='fk_sofor_hat', ondelete='SET NULL'),
    sa.PrimaryKeyConstraint('sofor_id', name=op.f('soforler_pkey'))
    )
    tablo('users',
    sa.Column('user_id', sa.Integer(), nullable=False),
    sa.Column('name', sa.String(length=100), nullable=False),
    sa.Column('surname', sa.String(length=100), nullable=False),
    sa.Column('email', sa.String(length=150), nullable=False),
    sa.Column('password_hash', sa.Text(), nullable=False),
    sa.Column('role_id', sa.Integer(), nullable=False),
    sa.Column('created_at', sa.DateTime(), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=True),
    sa.ForeignKeyConstraint(['role_id'], ['role.role_id'], name=op.f('users_role_id_fkey')),
    sa.PrimaryKeyConstraint('user_id', name=op.f('users_pkey')),
    sa.UniqueConstraint('email', name=op.f('users_email_key'))
    )
    tablo('hareket_saatleri',
    sa.Column('hareket_id', sa.Integer(), nullable=False),
    sa.Column('yon_id', sa.Integer(), nullable=False),
    sa.Column('gun', sa.String(length=20), nullable=False),
    sa.Column('saat', sa.Time(), nullable=False),
    sa.Column('aciklama', sa.String(length=100), nullable=True),
    sa.Column('created_at', sa.DateTime(), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=True),
    sa.CheckConstraint("gun IN ('pazartesi', 'sali', 'carsamba', 'persembe', 'cuma', 'cumartesi', 'pazar')", name='hareket_saatleri_gun_check'),
    sa.ForeignKeyConstraint(['yon_id'], ['hat_yonleri.yon_id'], name=op.f('hareket_saatleri_yon_id_fkey'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('hareket_id', name=op.f('hareket_saatleri_pkey')),
    sa.UniqueConstraint('yon_id', 'gun', 'saat', name=op.f('hareket_saatleri_yon_id_gun_saat_key'))
    )
    tablo('hat_yonu_duraklari',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('yon_id', sa.Integer(), nullable=False),
    sa.Column('durak_id', sa.Integer(), nullable=False),
    sa.Column('durak_sirasi', sa.Integer(), nullable=False),
    sa.ForeignKeyConstraint(['durak_id'], ['duraklar.durak_id'], name=op.f('hat_yonu_duraklari_durak_id_fkey'), ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['yon_id'], ['hat_yonleri.yon_id'], name=op.f('hat_yonu_duraklari_yon_id_fkey'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('hat_yonu_duraklari_pkey')),
    sa.UniqueConstraint('yon_id', 'durak_id', name=op.f('hat_yonu_duraklari_yon_id_durak_id_key')),
    sa.UniqueConstraint('yon_id', 'durak_sirasi', name=op.f('hat_yonu_duraklari_yon_id_durak_sirasi_key'))
    )
    indeks('ix_hat_yonu_duraklari_durak', 'hat_yonu_duraklari', ['durak_id'])

    tablo('otobusler',
    sa.Column('otobus_id', sa.Integer(), nullable=False),
    sa.Column('plaka', sa.String(length=20), nullable=False),
    sa.Column('marka', sa.String(length=50), nullable=True),
    sa.Column('model', sa.String(length=50), nullable=True),
    sa.Column('kapasite', sa.Integer(), nullable=True),
    sa.Column('kilometre', sa.Integer(), server_default='0', nullable=True),
    sa.Column('durum', sa.String(length=20), server_default='Garajda', nullable=True),
    sa.Column('yogunluk', sa.String(length=20), server_default='Düşük', nullable=True),
    sa.Column('kamera_yolu', sa.String(length=255), nullable=True),
    sa.Column('sofor_id', sa.Integer(), nullable=True),
    sa.Column('son_goruntu_zamani', sa.DateTime(), nullable=True),
    sa.Column('yolcu_sayisi', sa.Integer(), nullable=True),
    sa.Column('doluluk_orani', sa.Integer(), nullable=True),
    sa.ForeignKeyConstraint(['sofor_id'], ['soforler.sofor_id'], name='fk_otobus_sofor'),
    sa.PrimaryKeyConstraint('otobus_id', name=op.f('otobusler_pkey')),
    sa.UniqueConstraint('plaka', name=op.f('otobusler_plaka_key'))
    )
    if 'hat_yonleri' in mevcut and 'guzergah' not in {c['name'] for c in denetci.get_columns('hat_yonleri')}:
        op.add_column('hat_yonleri', sa.Column(
            'guzergah', sa.JSON().with_variant(postgresql.JSONB(), 'postgresql')))


def downgrade():
    raise RuntimeError('Temel şema geri alınamaz: tüm veriler silinirdi.')
