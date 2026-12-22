"""
MOTAŞ'ın herkese açık hat sayfalarından durak koordinatlarını, yön bazlı durak
sıralarını ve güzergâh çizgilerini indirip tek bir JSON dosyasında toplar.
Hiçbir güncel hatta geçmeyen ama veritabanında kayıtlı duraklar için tekil
durak sayfalarına da bakar (veritabanı yalnızca okunur).

    python database/motas_verisi_indir.py            # -> exports/motas_hatlar.json

Yalnızca site haritasındaki sayfalar okunur (robots.txt'in yasakladığı /api/
kullanılmaz) ve aynı anda en çok 3 istek gönderilir.
İçe aktarma için: database/konum_ice_aktar.py
"""
import json
import os
import re
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CIKTI = os.path.join(KOK, "exports", "motas_hatlar.json")
SITE_HARITASI = "https://motas.com.tr/sitemap.xml"
PARCA_RE = re.compile(r'self\.__next_f\.push\(\[1,("(?:[^"\\]|\\.)*")\]\)')


def getir(url, deneme=3):
    istek = urllib.request.Request(url, headers={"User-Agent": "transit-import-script/1.0"})
    for i in range(deneme):
        try:
            with urllib.request.urlopen(istek, timeout=30) as r:
                return r.read().decode("utf-8")
        except OSError:
            if i == deneme - 1:
                raise
            time.sleep(2 * (i + 1))


def gomulu_nesne(html, anahtar):
    """Sayfaya gömülü Next.js verisinden "anahtar": {...} nesnesini okur."""
    metin = "".join(json.loads(p) for p in PARCA_RE.findall(html))
    isaret = f'"{anahtar}":'
    konum = metin.find(isaret + "{")
    if konum < 0:
        raise ValueError(f"{anahtar} verisi bulunamadı")
    return json.JSONDecoder().raw_decode(metin, konum + len(isaret))[0]


def durak_sadelestir(d):
    kod = str(d["id"])
    ad = re.sub(rf"^{re.escape(kod)}\s*-?\s*", "", d.get("name") or "").strip()
    return {"kod": kod, "ad": ad, "lat": d.get("latitude"), "lon": d.get("longitude")}


def hat_sayfasini_coz(html):
    r = gomulu_nesne(html, "route")
    cizgi = {}
    for v in r.get("variants") or []:
        if v["direction"] in cizgi and not v.get("is_primary"):
            continue
        noktalar = sorted(v.get("coordinates") or [], key=lambda c: c["sequence"])
        cizgi[v["direction"]] = [[c["latitude"], c["longitude"]] for c in noktalar]
    return {
        "kod": r["code"], "ad": r["name"], "slug": r["slug"],
        "gidis": [durak_sadelestir(d) for d in r.get("departureStops") or []],
        "donus": [durak_sadelestir(d) for d in r.get("arrivalStops") or []],
        "gidis_cizgi": cizgi.get("departure", []),
        "donus_cizgi": cizgi.get("arrival", []),
    }


def durak_sayfasini_coz(html):
    return durak_sadelestir(gomulu_nesne(html, "stop"))


def hepsini_getir(adresler, coz):
    def isle(url):
        try:
            return coz(getir(url))
        except Exception as e:
            print(f"ATLANDI {url}: {e}", file=sys.stderr)

    with ThreadPoolExecutor(3) as havuz:
        return [x for x in havuz.map(isle, adresler) if x]


def db_durak_kodlari():
    sys.path.insert(0, os.path.join(KOK, "database"))
    from migrate_password_hash import baglan
    conn = baglan()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT durak_kodu FROM duraklar")
            return {r[0] for r in cur.fetchall()}
    finally:
        conn.close()


def main():
    harita = getir(SITE_HARITASI)
    hat_adresleri = sorted(set(re.findall(r"https://motas\.com\.tr/ulasim/hatlar/[^<\s]+", harita)))
    durak_adresleri = dict(
        (kod, url) for url, kod in re.findall(r"(https://motas\.com\.tr/ulasim/duraklar/(\d+)[^<\s]*)", harita))

    hatlar = hepsini_getir(hat_adresleri, hat_sayfasini_coz)
    bilinen = {d["kod"] for h in hatlar for d in h["gidis"] + h["donus"]}
    eksik = sorted(db_durak_kodlari() - bilinen)
    duraklar = hepsini_getir([durak_adresleri[k] for k in eksik if k in durak_adresleri], durak_sayfasini_coz)

    os.makedirs(os.path.dirname(CIKTI), exist_ok=True)
    with open(CIKTI, "w", encoding="utf-8") as f:
        json.dump({"hatlar": hatlar, "duraklar": duraklar}, f, ensure_ascii=False)
    print(f"{len(hatlar)}/{len(hat_adresleri)} hat, hat dışı {len(duraklar)}/{len(eksik)} durak -> {CIKTI}")
    sayfasiz = [k for k in eksik if k not in durak_adresleri]
    if sayfasiz:
        print("Resmi sayfası olmayan duraklar:", ", ".join(sayfasiz))


if __name__ == "__main__":
    main()
