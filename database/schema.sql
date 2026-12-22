-- MOTAŞ Smart Dispatch System - PostgreSQL şeması
-- Kullanım:  psql "$DATABASE_URL" -f database/schema.sql
-- Betik idempotenttir (tekrar çalıştırılabilir). Örnek veri en sondadır.

BEGIN;

-- --------------------------------------------------
-- Kullanıcılar
-- --------------------------------------------------
CREATE TABLE IF NOT EXISTS role (
    role_id   SMALLINT PRIMARY KEY,
    role_name VARCHAR(50) NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS users (
    user_id       SERIAL PRIMARY KEY,
    name          VARCHAR(100) NOT NULL,
    surname       VARCHAR(100) NOT NULL,
    email         VARCHAR(254) NOT NULL,
    password_hash TEXT NOT NULL,
    role_id       SMALLINT NOT NULL DEFAULT 2 REFERENCES role(role_id),
    created_at    TIMESTAMP NOT NULL DEFAULT NOW()
);
-- E-posta büyük/küçük harf duyarsız benzersiz (uygulama LOWER(email) ile arar)
CREATE UNIQUE INDEX IF NOT EXISTS ux_users_email_lower ON users (LOWER(email));

-- --------------------------------------------------
-- Hat / Durak / Sefer
-- --------------------------------------------------
CREATE TABLE IF NOT EXISTS hatlar (
    hat_id   SERIAL PRIMARY KEY,
    hat_kodu VARCHAR(20)  NOT NULL UNIQUE,
    hat_adi  VARCHAR(200) NOT NULL,
    aktif    BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TABLE IF NOT EXISTS duraklar (
    durak_id  SERIAL PRIMARY KEY,
    durak_kodu VARCHAR(30) UNIQUE,
    durak_adi VARCHAR(200) NOT NULL,
    latitude  NUMERIC(9,6) CHECK (latitude  BETWEEN -90  AND 90),
    longitude NUMERIC(9,6) CHECK (longitude BETWEEN -180 AND 180),
    aktif     BOOLEAN NOT NULL DEFAULT TRUE
);
CREATE INDEX IF NOT EXISTS ix_duraklar_adi ON duraklar (durak_adi);

CREATE TABLE IF NOT EXISTS hat_durak (
    id           SERIAL PRIMARY KEY,
    hat_id       INTEGER NOT NULL REFERENCES hatlar(hat_id)   ON DELETE CASCADE,
    durak_id     INTEGER NOT NULL REFERENCES duraklar(durak_id) ON DELETE CASCADE,
    durak_sirasi INTEGER NOT NULL CHECK (durak_sirasi > 0),
    UNIQUE (hat_id, durak_sirasi)
);
CREATE INDEX IF NOT EXISTS ix_hat_durak_durak ON hat_durak (durak_id);

CREATE TABLE IF NOT EXISTS seferler (
    sefer_id SERIAL PRIMARY KEY,
    hat_id   INTEGER NOT NULL REFERENCES hatlar(hat_id) ON DELETE CASCADE,
    gun_tipi VARCHAR(20) NOT NULL
             CHECK (gun_tipi IN ('Hafta İçi', 'Hafta Sonu', 'Cumartesi', 'Pazar', 'Resmi Tatil')),
    yon      VARCHAR(10) NOT NULL CHECK (yon IN ('Gidiş', 'Dönüş')),
    saat     TIME NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_seferler_hat ON seferler (hat_id, gun_tipi, yon, saat);

-- --------------------------------------------------
-- Yön bazlı durak sırası ve güzergâh (migrate_faz3.sql ile aynı)
-- --------------------------------------------------
CREATE TABLE IF NOT EXISTS hat_yonleri (
    yon_id      SERIAL PRIMARY KEY,
    hat_id      INTEGER NOT NULL REFERENCES hatlar(hat_id) ON DELETE CASCADE,
    yon_tipi    VARCHAR(20) NOT NULL CHECK (yon_tipi IN ('gidis', 'donus', 'ring')),
    yon_basligi VARCHAR(255),
    aktif       BOOLEAN DEFAULT TRUE,
    UNIQUE (hat_id, yon_tipi)
);
-- Güzergâh çizgisi: [[enlem, boylam], ...]
ALTER TABLE hat_yonleri ADD COLUMN IF NOT EXISTS guzergah JSONB;

CREATE TABLE IF NOT EXISTS hat_yonu_duraklari (
    id           SERIAL PRIMARY KEY,
    yon_id       INTEGER NOT NULL REFERENCES hat_yonleri(yon_id) ON DELETE CASCADE,
    durak_id     INTEGER NOT NULL,
    durak_sirasi INTEGER NOT NULL,
    UNIQUE (yon_id, durak_id),
    UNIQUE (yon_id, durak_sirasi)
);
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_constraint
                   WHERE conrelid = 'hat_yonu_duraklari'::regclass
                     AND confrelid = 'duraklar'::regclass) THEN
        ALTER TABLE hat_yonu_duraklari
            ADD CONSTRAINT hat_yonu_duraklari_durak_id_fkey
            FOREIGN KEY (durak_id) REFERENCES duraklar(durak_id) ON DELETE CASCADE;
    END IF;
END $$;
CREATE INDEX IF NOT EXISTS ix_hat_yonu_duraklari_durak ON hat_yonu_duraklari (durak_id);
CREATE INDEX IF NOT EXISTS ix_duraklar_konum ON duraklar (latitude, longitude);

-- Bir duraktan geçen hatlar: yön verisi + (yalnızca orada olmayan) eski kayıtlar
CREATE OR REPLACE VIEW hat_durak_tum AS
SELECT y.hat_id, yd.durak_id, yd.durak_sirasi, y.yon_tipi::text AS yon_tipi
FROM hat_yonu_duraklari yd
JOIN hat_yonleri y ON y.yon_id = yd.yon_id AND y.aktif
UNION ALL
SELECT hd.hat_id, hd.durak_id, hd.durak_sirasi, NULL::text
FROM hat_durak hd
WHERE NOT EXISTS (
    SELECT 1 FROM hat_yonu_duraklari yd
    JOIN hat_yonleri y ON y.yon_id = yd.yon_id AND y.aktif
    WHERE y.hat_id = hd.hat_id AND yd.durak_id = hd.durak_id);

-- --------------------------------------------------
-- Araç / Şoför
-- --------------------------------------------------
CREATE TABLE IF NOT EXISTS otobusler (
    otobus_id          SERIAL PRIMARY KEY,
    plaka              VARCHAR(20) NOT NULL UNIQUE,
    marka              VARCHAR(100),
    model              VARCHAR(100),
    kapasite           INTEGER CHECK (kapasite >= 0),
    kilometre          INTEGER CHECK (kilometre >= 0),
    durum              VARCHAR(20) NOT NULL DEFAULT 'Garajda'
                       CHECK (durum IN ('Aktif', 'Seferde', 'Garajda', 'Bakımda', 'Pasif')),
    yogunluk           VARCHAR(20) DEFAULT 'Düşük',
    kamera_yolu        TEXT,
    son_goruntu_zamani TIMESTAMP,
    yolcu_sayisi       INTEGER NOT NULL DEFAULT 0 CHECK (yolcu_sayisi >= 0),
    doluluk_orani      NUMERIC(5,2) NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS soforler (
    sofor_id   SERIAL PRIMARY KEY,
    ad         VARCHAR(100) NOT NULL,
    soyad      VARCHAR(100) NOT NULL,
    telefon    VARCHAR(30),
    ehliyet_no VARCHAR(50),
    durum      VARCHAR(20) NOT NULL DEFAULT 'Aktif',
    hat_id     INTEGER REFERENCES hatlar(hat_id) ON DELETE SET NULL,
    created_at TIMESTAMP NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS ix_soforler_hat ON soforler (hat_id);

-- --------------------------------------------------
-- İçerik ve başvurular
-- --------------------------------------------------
CREATE TABLE IF NOT EXISTS duyurular (
    duyuru_id     SERIAL PRIMARY KEY,
    baslik        VARCHAR(250) NOT NULL,
    aciklama      TEXT,
    gorsel_yolu   TEXT,
    video_yolu    TEXT,
    yayin_durumu  BOOLEAN NOT NULL DEFAULT TRUE,
    created_at    TIMESTAMP NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS ix_duyurular_yayin ON duyurular (yayin_durumu, created_at DESC);

CREATE TABLE IF NOT EXISTS sikayet_talepler (
    id            SERIAL PRIMARY KEY,
    ad_soyad      VARCHAR(200) NOT NULL,
    email         VARCHAR(254),
    telefon       VARCHAR(30),
    basvuru_turu  VARCHAR(30) NOT NULL,
    konu          VARCHAR(250) NOT NULL,
    mesaj         TEXT NOT NULL,
    durum         VARCHAR(20) NOT NULL DEFAULT 'Beklemede',
    admin_notu    TEXT,
    created_at    TIMESTAMP NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS ix_sikayet_durum ON sikayet_talepler (durum, created_at DESC);

CREATE TABLE IF NOT EXISTS kayip_esya_basvurulari (
    id           SERIAL PRIMARY KEY,
    ad_soyad     VARCHAR(200) NOT NULL,
    telefon      VARCHAR(30),
    email        VARCHAR(254),
    esya_turu    VARCHAR(100),
    hat_bilgisi  VARCHAR(200),
    kayip_tarihi DATE,
    aciklama     TEXT,
    created_at   TIMESTAMP NOT NULL DEFAULT NOW()
);

-- --------------------------------------------------
-- Örnek veri (yalnızca geliştirme için)
-- --------------------------------------------------
INSERT INTO role (role_id, role_name) VALUES (1, 'Admin'), (2, 'Kullanıcı')
ON CONFLICT (role_id) DO NOTHING;

INSERT INTO hatlar (hat_kodu, hat_adi, aktif) VALUES
    ('1',  'Örnek Hat 1 (Merkez - Üniversite)', TRUE),
    ('2',  'Örnek Hat 2 (Merkez - Hastane)',    TRUE)
ON CONFLICT (hat_kodu) DO NOTHING;

INSERT INTO duraklar (durak_kodu, durak_adi, latitude, longitude, aktif) VALUES
    ('D001', 'Örnek Durak - Merkez',     38.355400, 38.309500, TRUE),
    ('D002', 'Örnek Durak - Üniversite', 38.332700, 38.449500, TRUE),
    ('D003', 'Örnek Durak - Hastane',    38.342000, 38.360000, TRUE)
ON CONFLICT (durak_kodu) DO NOTHING;

INSERT INTO hat_durak (hat_id, durak_id, durak_sirasi)
SELECT h.hat_id, d.durak_id, v.sira
FROM (VALUES ('1','D001',1), ('1','D002',2), ('2','D001',1), ('2','D003',2)) AS v(hat, durak, sira)
JOIN hatlar   h ON h.hat_kodu   = v.hat
JOIN duraklar d ON d.durak_kodu = v.durak
ON CONFLICT DO NOTHING;

INSERT INTO seferler (hat_id, gun_tipi, yon, saat)
SELECT h.hat_id, 'Hafta İçi', 'Gidiş', t::time
FROM hatlar h, (VALUES ('07:00'), ('08:00'), ('17:00')) AS x(t)
WHERE NOT EXISTS (SELECT 1 FROM seferler s WHERE s.hat_id = h.hat_id);

-- Not: Admin hesabı için önce /register ile kayıt olun, sonra:
--   UPDATE users SET role_id = 1 WHERE email = 'sizin@mailiniz.com';

COMMIT;
