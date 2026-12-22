"""Konum yardımcıları: koordinat doğrulama ve toplu konum tablosu okuma."""
import re

from psycopg2.extras import execute_values

# Malatya ili ve hemen çevresi (tüm hat uç noktaları bu kutunun içindedir)
ENLEM_ARALIGI = (37.8, 39.2)
BOYLAM_ARALIGI = (37.0, 39.3)

_SAYI_RE = re.compile(r"^[+-]?\d{1,3}(?:[.,]\d+)?$")

SUTUN_ADLARI = {
    "durak_kodu": ("durak_kodu", "durak kodu", "kod", "stop_code", "ref"),
    "latitude": ("latitude", "enlem", "lat", "stop_lat"),
    "longitude": ("longitude", "boylam", "lon", "lng", "stop_lon"),
}


class KonumHatasi(ValueError):
    """Kullanıcıya gösterilmesi güvenli, Türkçe açıklaması olan hata."""

    def __init__(self, mesaj):
        super().__init__(mesaj)
        self.mesaj = mesaj


class KoordinatHatasi(KonumHatasi):
    pass


def _sayi(deger, ad):
    metin = str(deger if deger is not None else "").strip()
    if not metin or metin.lower() == "nan":
        raise KoordinatHatasi(f"{ad} boş olamaz.")
    if not _SAYI_RE.match(metin):
        raise KoordinatHatasi(f"{ad} geçerli bir sayı değil: {metin[:30]}")
    return float(metin.replace(",", "."))


def koordinat_dogrula(enlem, boylam):
    """(enlem, boylam) çiftini 6 haneye yuvarlanmış float olarak döndürür.

    Ondalık ayırıcı virgül veya nokta olabilir. Sayı değilse, Malatya dışındaysa
    ya da enlem/boylam yer değiştirmiş görünüyorsa KoordinatHatasi fırlatır.
    """
    lat, lon = _sayi(enlem, "Enlem"), _sayi(boylam, "Boylam")
    if not (ENLEM_ARALIGI[0] <= lat <= ENLEM_ARALIGI[1]
            and BOYLAM_ARALIGI[0] <= lon <= BOYLAM_ARALIGI[1]):
        raise KoordinatHatasi(
            f"Konum Malatya sınırları dışında: {lat}, {lon} "
            f"(enlem {ENLEM_ARALIGI[0]}–{ENLEM_ARALIGI[1]}, "
            f"boylam {BOYLAM_ARALIGI[0]}–{BOYLAM_ARALIGI[1]} olmalı).")
    return round(lat, 6), round(lon, 6)


def konum_tablosu_oku(dosya, dosya_adi):
    """CSV/XLSX dosyasını okur; (geçerli {kod: (lat, lon)}, hata listesi) döndürür."""
    import pandas as pd

    ad = (dosya_adi or "").lower()
    if ad.endswith(".csv"):
        # sep=None: virgül veya noktalı virgül ayırıcıyı kendisi bulur
        df = pd.read_csv(dosya, dtype=str, sep=None, engine="python", encoding="utf-8-sig")
    elif ad.endswith(".xlsx"):
        df = pd.read_excel(dosya, dtype=str)
    else:
        raise KonumHatasi("Yalnızca .csv veya .xlsx dosyası yüklenebilir.")

    basliklar = {str(s).strip().lower(): s for s in df.columns}
    secili = {}
    for hedef, adaylar in SUTUN_ADLARI.items():
        bulunan = next((basliklar[a] for a in adaylar if a in basliklar), None)
        if bulunan is None:
            raise KonumHatasi(f"'{hedef}' sütunu bulunamadı.")
        secili[hedef] = bulunan

    konumlar, hatalar = {}, []
    satirlar = zip(df[secili["durak_kodu"]], df[secili["latitude"]], df[secili["longitude"]])
    for no, (kod, enlem, boylam) in enumerate(satirlar, start=2):
        kod = "" if pd.isna(kod) else str(kod).strip()
        if not kod:
            hatalar.append(f"Satır {no}: durak kodu boş.")
            continue
        try:
            konumlar[kod] = koordinat_dogrula(enlem, boylam)
        except KoordinatHatasi as e:
            hatalar.append(f"Satır {no} ({kod}): {e.mesaj}")
    return konumlar, hatalar


def konumlari_yaz(cur, konumlar, uzerine_yaz=False):
    """{durak_kodu: (lat, lon)} kaydeder; (güncellenen, bilinmeyen kodlar) döndürür."""
    cur.execute("SELECT durak_kodu FROM duraklar WHERE durak_kodu = ANY(%s)", (list(konumlar),))
    bilinen = {r[0] for r in cur.fetchall()}
    satirlar = [(k, *konumlar[k]) for k in sorted(bilinen)]
    if not satirlar:
        return 0, sorted(konumlar)
    kosul = "" if uzerine_yaz else "AND (d.latitude IS NULL OR d.longitude IS NULL)"
    guncellenen = execute_values(cur, f"""
        UPDATE duraklar d SET latitude = v.lat, longitude = v.lon
        FROM (VALUES %s) AS v(kod, lat, lon)
        WHERE d.durak_kodu = v.kod {kosul}
        RETURNING d.durak_id
    """, satirlar, template="(%s, %s::numeric, %s::numeric)", page_size=1000, fetch=True)
    return len(guncellenen), sorted(set(konumlar) - bilinen)
