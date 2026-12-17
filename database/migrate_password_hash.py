"""
Migrasyon: users.password (düz metin) -> users.password_hash (werkzeug hash)

Kullanım:
    python database/migrate_password_hash.py              # hash'le, eski sütunu KORU
    python database/migrate_password_hash.py --drop-plain # hash'leri doğruladıktan sonra
                                                          # düz metin sütununu SİL

Önerilen sıra:
  1) Veritabanı yedeği alın (pg_dump).
  2) Betiği --drop-plain olmadan çalıştırın, giriş yapmayı test edin.
  3) Betiği --drop-plain ile tekrar çalıştırıp düz metin şifreleri kalıcı silin.

Betik idempotenttir: tekrar çalıştırmak zaten hash'lenmiş kayıtlara dokunmaz.
"""
import argparse
import os
import sys

# Proje kökünü import yoluna ekle (config.py için)
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import psycopg2
from urllib.parse import urlparse
from werkzeug.security import generate_password_hash


def baglan():
    from dotenv import load_dotenv

    kok = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    load_dotenv(os.path.join(kok, "ai.env"))

    uri = os.getenv("DATABASE_URL")
    if not uri:
        sys.exit("DATABASE_URL tanımlı değil (ai.env veya ortam değişkeni).")

    u = urlparse(uri)
    return psycopg2.connect(
        host=u.hostname, database=u.path[1:], user=u.username,
        password=u.password, port=u.port,
    )


def sutun_var_mi(cur, sutun):
    cur.execute(
        """
        SELECT 1 FROM information_schema.columns
        WHERE table_name = 'users' AND column_name = %s
        """,
        (sutun,),
    )
    return cur.fetchone() is not None


def migrate(conn, drop_plain=False):
    with conn.cursor() as cur:
        if not sutun_var_mi(cur, "password_hash"):
            cur.execute("ALTER TABLE users ADD COLUMN password_hash TEXT")
            print("password_hash sütunu eklendi.")

        if sutun_var_mi(cur, "password"):
            cur.execute(
                "SELECT user_id, password FROM users "
                "WHERE password_hash IS NULL AND password IS NOT NULL"
            )
            satirlar = cur.fetchall()
            for user_id, duz in satirlar:
                cur.execute(
                    "UPDATE users SET password_hash = %s WHERE user_id = %s",
                    (generate_password_hash(duz), user_id),
                )
            print(f"{len(satirlar)} kullanıcının şifresi hash'lendi.")

            if drop_plain:
                cur.execute("SELECT COUNT(*) FROM users WHERE password_hash IS NULL")
                if cur.fetchone()[0]:
                    conn.rollback()
                    sys.exit("Hash'siz kullanıcı var; düz metin sütunu silinmedi.")
                cur.execute("ALTER TABLE users DROP COLUMN password")
                print("Düz metin 'password' sütunu silindi.")
            else:
                print("UYARI: Düz metin 'password' sütunu hâlâ duruyor. "
                      "Giriş testinden sonra --drop-plain ile silin.")

        cur.execute("ALTER TABLE users ALTER COLUMN password_hash SET NOT NULL")

    conn.commit()


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--drop-plain", action="store_true", help="düz metin password sütununu sil")
    args = ap.parse_args()

    baglanti = baglan()
    try:
        migrate(baglanti, drop_plain=args.drop_plain)
    except Exception:
        baglanti.rollback()
        raise
    finally:
        baglanti.close()
