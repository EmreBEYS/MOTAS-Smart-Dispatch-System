"""
Durak konumlarını ve hat güzergâhlarını veritabanına aktarır.

    python database/konum_ice_aktar.py                     # deneme: ne değişeceğini yazar
    python database/konum_ice_aktar.py --uygula            # MOTAŞ verisini işler
    python database/konum_ice_aktar.py duraklar.csv --uygula   # yalnızca koordinat (CSV/XLSX)

Önce: `flask db upgrade` ve database/motas_verisi_indir.py
Var olan koordinatlara dokunulmaz (değiştirmek için --uzerine-yaz). Hiçbir hat,
durak, hat_durak veya sefer kaydı silinmez; yalnızca işlenen hattın yön verisi
(hat_yonleri / hat_yonu_duraklari) yenilenir.
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from psycopg2.extras import Json, execute_values

from motas_app import KOK, create_app
from motas_app.extensions import db
from motas_app.services.konum import KoordinatHatasi, konum_tablosu_oku, konumlari_yaz, koordinat_dogrula


def kaynak_hat_bul(hat_kodu, hat_adi, kaynak):
    """DB hattının resmi karşılığı: önce addaki varyant (ör. 28B-Y), sonra hat kodu."""
    varyant = (hat_adi or "").split(" ")[0]
    return kaynak.get(varyant) or kaynak.get(hat_kodu)


def motas_verisini_isle(cur, veri, uzerine_yaz=False):
    kaynak = {h["kod"]: h for h in veri["hatlar"]}
    konumlar, adlar, hatali = {}, {}, []
    tum_duraklar = [d for h in veri["hatlar"] for d in h["gidis"] + h["donus"]] + veri["duraklar"]
    for d in tum_duraklar:
        adlar[d["kod"]] = d["ad"] or f"Durak {d['kod']}"
        try:
            konumlar[d["kod"]] = koordinat_dogrula(d["lat"], d["lon"])
        except KoordinatHatasi as e:
            hatali.append(f"{d['kod']}: {e}")

    cur.execute("SELECT hat_id, hat_kodu, hat_adi FROM hatlar ORDER BY hat_id")
    eslesen, eslesmeyen = [], []
    for hat_id, kod, ad in cur.fetchall():
        h = kaynak_hat_bul(kod, ad, kaynak)
        if h:
            eslesen.append((hat_id, h))
        else:
            eslesmeyen.append(kod)

    # Eşleşen hatların kullandığı ama DB'de olmayan duraklar
    gerekli = {d["kod"] for _, h in eslesen for d in h["gidis"] + h["donus"]} & konumlar.keys()
    cur.execute("SELECT durak_kodu FROM duraklar")
    yeni = sorted(gerekli - {r[0] for r in cur.fetchall()})
    if yeni:
        execute_values(cur, "INSERT INTO duraklar (durak_kodu, durak_adi, latitude, longitude, aktif) VALUES %s",
                       [(k, adlar[k], *konumlar[k], True) for k in yeni])
    guncellenen, _ = konumlari_yaz(db.session, konumlar, uzerine_yaz)

    cur.execute("SELECT durak_kodu, durak_id FROM duraklar")
    durak_id = dict(cur.fetchall())
    for hat_id, h in eslesen:
        # Satırlar silinmez: hareket_saatleri yon_id'ye bağlıdır
        cur.execute("UPDATE hat_yonleri SET aktif = FALSE WHERE hat_id = %s", (hat_id,))
        for alan in ("gidis", "donus"):
            idler = [durak_id[d["kod"]] for d in h[alan] if d["kod"] in durak_id]
            if not idler:
                continue
            yon = "ring" if alan == "gidis" and not h["donus"] else alan
            baslik = f"{h[alan][0]['ad']} → {h[alan][-1]['ad']}"[:150]
            cizgi = h[alan + "_cizgi"]
            cur.execute("""
                INSERT INTO hat_yonleri (hat_id, yon_tipi, yon_basligi, aktif, guzergah)
                VALUES (%s, %s, %s, TRUE, %s)
                ON CONFLICT (hat_id, yon_tipi) DO UPDATE
                SET yon_basligi = EXCLUDED.yon_basligi, aktif = TRUE, guzergah = EXCLUDED.guzergah
                RETURNING yon_id
            """, (hat_id, yon, baslik, Json(cizgi) if len(cizgi) > 1 else None))
            yon_id = cur.fetchone()[0]
            cur.execute("DELETE FROM hat_yonu_duraklari WHERE yon_id = %s", (yon_id,))
            execute_values(cur, "INSERT INTO hat_yonu_duraklari (yon_id, durak_id, durak_sirasi) VALUES %s",
                           [(yon_id, d, i) for i, d in enumerate(idler, 1)], page_size=1000)

    return {
        "koordinatı yazılan durak": guncellenen,
        "eklenen yeni durak": len(yeni),
        "yön verisi işlenen hat": len(eslesen),
        "resmi karşılığı olmayan hat": eslesmeyen,
        "geçersiz koordinat": hatali,
        "kaynakta olup DB'de olmayan hat": sorted(kaynak.keys() - {h["kod"] for _, h in eslesen}),
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("dosya", nargs="?", default=os.path.join(KOK, "exports", "motas_hatlar.json"))
    ap.add_argument("--uygula", action="store_true", help="değişiklikleri kaydet")
    ap.add_argument("--uzerine-yaz", action="store_true", help="dolu koordinatları da değiştir")
    a = ap.parse_args()

    with create_app().app_context():
        cur = db.session.connection().connection.cursor()  # oturumla aynı transaction
        if a.dosya.endswith(".json"):
            with open(a.dosya, encoding="utf-8") as f:
                sonuc = motas_verisini_isle(cur, json.load(f), a.uzerine_yaz)
        else:
            konumlar, hatalar = konum_tablosu_oku(a.dosya, a.dosya)
            n, bilinmeyen = konumlari_yaz(db.session, konumlar, a.uzerine_yaz)
            sonuc = {"koordinatı yazılan durak": n, "bilinmeyen kod": bilinmeyen, "hata": hatalar}
        for k, v in sonuc.items():
            print(f"{k}: {v if not isinstance(v, list) else f'{len(v)} {v[:40]}'}")
        if a.uygula:
            db.session.commit()
            print("KAYDEDİLDİ.")
        else:
            db.session.rollback()
            print("DENEME: hiçbir şey kaydedilmedi. Kaydetmek için --uygula ekleyin.")


if __name__ == "__main__":
    main()
