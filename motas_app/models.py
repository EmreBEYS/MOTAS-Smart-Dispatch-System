from sqlalchemy import CheckConstraint, ForeignKey, Index, JSON, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import JSONB
from werkzeug.security import check_password_hash, generate_password_hash

from .extensions import db

Json = JSON().with_variant(JSONB(), "postgresql")

GUN_TIPLERI = ("Hafta İçi", "Hafta Sonu", "Resmi Tatil")
YONLER = ("Gidiş", "Dönüş")
ARAC_DURUMLARI = ("Aktif", "Seferde", "Garajda", "Bakımda", "Pasif")
YOGUNLUKLAR = ("Düşük", "Orta", "Yüksek")
SOFOR_DURUMLARI = ("Aktif", "İzinli", "Pasif")
BASVURU_TURLERI = ("Şikayet", "Talep", "Öneri", "Kayıp Eşya")
BASVURU_DURUMLARI = ("Beklemede", "İnceleniyor", "Çözüldü", "Reddedildi")
YON_ETIKETLERI = {"gidis": "Gidiş", "donus": "Dönüş", "ring": "Tek yön / ring"}


def _pk():
    return db.mapped_column(db.Integer, primary_key=True)


def _aktif():
    return db.mapped_column(db.Boolean, default=True, server_default=db.true())


def _created_at():
    return db.mapped_column(db.DateTime, server_default=func.current_timestamp())


def _hat_fk(**kw):
    return db.mapped_column(ForeignKey("hatlar.hat_id", ondelete="CASCADE"), **kw)


def _durak_fk(**kw):
    return db.mapped_column(ForeignKey("duraklar.durak_id", ondelete="CASCADE"), **kw)


# ---------------------------------------------------------------- Kullanıcılar

class Role(db.Model):
    __tablename__ = "role"

    ADMIN, KULLANICI, OPERATOR = 1, 2, 3
    ETIKETLER = {ADMIN: "Yönetici", KULLANICI: "Kullanıcı", OPERATOR: "Operatör"}

    role_id = _pk()
    role_name = db.mapped_column(db.String(20), nullable=False, unique=True)

    @property
    def etiket(self):
        return self.ETIKETLER.get(self.role_id, self.role_name)


class User(db.Model):
    __tablename__ = "users"

    user_id = _pk()
    name = db.mapped_column(db.String(100), nullable=False)
    surname = db.mapped_column(db.String(100), nullable=False)
    email = db.mapped_column(db.String(150), nullable=False, unique=True)
    password_hash = db.mapped_column(db.Text, nullable=False)
    role_id = db.mapped_column(ForeignKey("role.role_id"), nullable=False, default=Role.KULLANICI)
    created_at = _created_at()

    role = db.relationship(Role, lazy="joined")

    def sifre_belirle(self, sifre):
        self.password_hash = generate_password_hash(sifre)

    def sifre_dogru_mu(self, sifre):
        return check_password_hash(self.password_hash, sifre)

    @property
    def admin_mi(self):
        return self.role_id == Role.ADMIN

    @property
    def panel_yetkisi(self):
        return self.role_id in (Role.ADMIN, Role.OPERATOR)

    def __str__(self):
        return self.email


# ------------------------------------------------------------ Hat / durak / sefer

class Hat(db.Model):
    __tablename__ = "hatlar"

    hat_id = _pk()
    hat_kodu = db.mapped_column(db.String(20), nullable=False, unique=True)
    hat_adi = db.mapped_column(db.Text, nullable=False)
    aktif = _aktif()

    yonler = db.relationship("HatYonu", back_populates="hat", passive_deletes=True)

    def __str__(self):
        return self.hat_kodu


class Durak(db.Model):
    __tablename__ = "duraklar"
    __table_args__ = (Index("ix_duraklar_konum", "latitude", "longitude"),)

    durak_id = _pk()
    durak_kodu = db.mapped_column(db.String(20), nullable=False, unique=True)
    durak_adi = db.mapped_column(db.Text, nullable=False)
    aktif = _aktif()
    latitude = db.mapped_column(db.Numeric(10, 7))
    longitude = db.mapped_column(db.Numeric(10, 7))

    @property
    def konum(self):
        if self.latitude is None or self.longitude is None:
            return None
        return float(self.latitude), float(self.longitude)

    def __str__(self):
        return f"{self.durak_kodu} {self.durak_adi}"


class HatDurak(db.Model):
    """Yön ayrımı olmayan eski durak listesi; yön verisi eksik hatlarda kullanılır."""
    __tablename__ = "hat_durak"
    __table_args__ = (UniqueConstraint("hat_id", "durak_id", "durak_sirasi"),)

    id = _pk()
    hat_id = _hat_fk()
    durak_id = _durak_fk(index=True)
    durak_sirasi = db.mapped_column(db.Integer)


class HatYonu(db.Model):
    __tablename__ = "hat_yonleri"
    __table_args__ = (
        UniqueConstraint("hat_id", "yon_tipi"),
        CheckConstraint("yon_tipi IN ('gidis', 'donus', 'ring')", name="hat_yonleri_yon_tipi_check"),
    )

    yon_id = _pk()
    hat_id = _hat_fk(nullable=False)
    yon_tipi = db.mapped_column(db.String(20), nullable=False)
    yon_basligi = db.mapped_column(db.String(255))
    aktif = _aktif()
    guzergah = db.mapped_column(Json)  # [[enlem, boylam], ...]

    hat = db.relationship(Hat, back_populates="yonler")

    @property
    def etiket(self):
        return YON_ETIKETLERI.get(self.yon_tipi, self.yon_tipi)


class HatYonuDurak(db.Model):
    __tablename__ = "hat_yonu_duraklari"
    __table_args__ = (
        UniqueConstraint("yon_id", "durak_id"),
        UniqueConstraint("yon_id", "durak_sirasi"),
        Index("ix_hat_yonu_duraklari_durak", "durak_id"),
    )

    id = _pk()
    yon_id = db.mapped_column(ForeignKey("hat_yonleri.yon_id", ondelete="CASCADE"), nullable=False)
    durak_id = _durak_fk(nullable=False)
    durak_sirasi = db.mapped_column(db.Integer, nullable=False)


class HareketSaati(db.Model):
    """Güne özel hareket saatleri (Faz 5 için ayrılmış; henüz kullanılmıyor)."""
    __tablename__ = "hareket_saatleri"
    __table_args__ = (
        UniqueConstraint("yon_id", "gun", "saat"),
        CheckConstraint("gun IN ('pazartesi', 'sali', 'carsamba', 'persembe', 'cuma', 'cumartesi', 'pazar')",
                        name="hareket_saatleri_gun_check"),
    )

    hareket_id = _pk()
    yon_id = db.mapped_column(ForeignKey("hat_yonleri.yon_id", ondelete="CASCADE"), nullable=False)
    gun = db.mapped_column(db.String(20), nullable=False)
    saat = db.mapped_column(db.Time, nullable=False)
    aciklama = db.mapped_column(db.String(100))
    created_at = _created_at()


class Sefer(db.Model):
    __tablename__ = "seferler"
    __table_args__ = (UniqueConstraint("hat_id", "gun_tipi", "yon", "saat"),)

    sefer_id = _pk()
    hat_id = _hat_fk()
    gun_tipi = db.mapped_column(db.String(30), nullable=False)
    yon = db.mapped_column(db.String(20), nullable=False)
    saat = db.mapped_column(db.Time, nullable=False)

    hat = db.relationship(Hat)

    def __str__(self):
        return f"{self.hat} {self.gun_tipi} {self.yon} {self.saat:%H:%M}"


# ---------------------------------------------------------------- Araç / şoför

class Sofor(db.Model):
    __tablename__ = "soforler"

    sofor_id = _pk()
    ad = db.mapped_column(db.String(50), nullable=False)
    soyad = db.mapped_column(db.String(50), nullable=False)
    telefon = db.mapped_column(db.String(20))
    ehliyet_no = db.mapped_column(db.String(50))
    durum = db.mapped_column(db.String(20), default="Aktif", server_default="Aktif")
    hat_id = db.mapped_column(ForeignKey("hatlar.hat_id", ondelete="SET NULL", name="fk_sofor_hat"))
    created_at = _created_at()

    hat = db.relationship(Hat)

    def __str__(self):
        return f"{self.ad} {self.soyad}"


class Otobus(db.Model):
    __tablename__ = "otobusler"

    otobus_id = _pk()
    plaka = db.mapped_column(db.String(20), nullable=False, unique=True)
    marka = db.mapped_column(db.String(50))
    model = db.mapped_column(db.String(50))
    kapasite = db.mapped_column(db.Integer)
    kilometre = db.mapped_column(db.Integer, default=0, server_default="0")
    durum = db.mapped_column(db.String(20), default="Garajda", server_default="Garajda")
    yogunluk = db.mapped_column(db.String(20), default="Düşük", server_default="Düşük")
    kamera_yolu = db.mapped_column(db.String(255))
    sofor_id = db.mapped_column(ForeignKey("soforler.sofor_id", name="fk_otobus_sofor"))
    son_goruntu_zamani = db.mapped_column(db.DateTime)
    yolcu_sayisi = db.mapped_column(db.Integer)
    doluluk_orani = db.mapped_column(db.Integer)

    sofor = db.relationship(Sofor)

    def __str__(self):
        return self.plaka


# ---------------------------------------------------------------- İçerik / başvuru

class Duyuru(db.Model):
    __tablename__ = "duyurular"

    duyuru_id = _pk()
    baslik = db.mapped_column(db.String(150), nullable=False)
    aciklama = db.mapped_column(db.Text, nullable=False)
    gorsel_yolu = db.mapped_column(db.String(255))
    yayin_durumu = _aktif()
    created_at = _created_at()
    video_yolu = db.mapped_column(db.String(255))

    def __str__(self):
        return self.baslik


class SikayetTalep(db.Model):
    __tablename__ = "sikayet_talepler"

    id = _pk()
    ad_soyad = db.mapped_column(db.String(120), nullable=False)
    email = db.mapped_column(db.String(150))
    telefon = db.mapped_column(db.String(30))
    basvuru_turu = db.mapped_column(db.String(50), nullable=False)
    konu = db.mapped_column(db.String(150), nullable=False)
    mesaj = db.mapped_column(db.Text, nullable=False)
    durum = db.mapped_column(db.String(30), default="Beklemede", server_default="Beklemede")
    admin_notu = db.mapped_column(db.Text)
    created_at = _created_at()

    def __str__(self):
        return f"#{self.id} {self.basvuru_turu}"


class KayipEsya(db.Model):
    __tablename__ = "kayip_esya_basvurulari"

    basvuru_id = _pk()
    ad_soyad = db.mapped_column(db.String(100), nullable=False)
    telefon = db.mapped_column(db.String(20), nullable=False)
    email = db.mapped_column(db.String(120))
    esya_turu = db.mapped_column(db.String(100), nullable=False)
    hat_bilgisi = db.mapped_column(db.String(100))
    kayip_tarihi = db.mapped_column(db.Date)
    aciklama = db.mapped_column(db.Text, nullable=False)
    durum = db.mapped_column(db.String(30), default="Beklemede", server_default="Beklemede")
    created_at = _created_at()

    def __str__(self):
        return f"#{self.basvuru_id} {self.esya_turu}"


# ---------------------------------------------------------------- Denetim

class DenetimKaydi(db.Model):
    """Admin panelinde kim, neyi, ne zaman değiştirdi. Uygulama yalnızca ekler."""
    __tablename__ = "denetim_kayitlari"
    __table_args__ = (Index("ix_denetim_kayitlari_tarih", "created_at"),)

    ISLEMLER = {"ekleme": "Ekleme", "guncelleme": "Güncelleme", "silme": "Silme", "toplu": "Toplu işlem"}

    kayit_id = _pk()
    # Kullanıcı silinse de kayıt kalır; e-posta o anki haliyle saklanır
    user_id = db.mapped_column(ForeignKey("users.user_id", ondelete="SET NULL"))
    user_email = db.mapped_column(db.String(150), nullable=False)
    islem = db.mapped_column(db.String(20), nullable=False)
    varlik = db.mapped_column(db.String(50), nullable=False)
    varlik_id = db.mapped_column(db.Integer)
    varlik_adi = db.mapped_column(db.String(200))
    degisiklik = db.mapped_column(Json)
    created_at = db.mapped_column(db.DateTime, nullable=False, server_default=func.current_timestamp())
