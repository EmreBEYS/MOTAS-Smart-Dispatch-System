-- Faz 3: yön bazlı durak sırası, güzergâh çizgisi ve konum indeksleri
-- Kullanım:  psql "$DATABASE_URL" -f database/migrate_faz3.sql
-- Betik idempotenttir ve mevcut hiçbir satırı silmez veya değiştirmez.

BEGIN;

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

COMMIT;
