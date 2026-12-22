"""Hat, durak ve sefer sorguları (halka açık sayfalar ve API için)."""
import math
from collections import defaultdict
from datetime import datetime
from zoneinfo import ZoneInfo

from sqlalchemy import func, select, union_all

from ..extensions import db
from ..metin import guzergah_adi, hat_sira_anahtari, sade
from ..models import GUN_TIPLERI, YONLER, Durak, Hat, HatDurak, HatYonu, HatYonuDurak, Sefer

SAAT_DILIMI = ZoneInfo("Europe/Istanbul")


def simdi():
    return datetime.now(SAAT_DILIMI)


def bugunun_gun_tipi(an=None):
    # Resmi tatil takvimi tutulmuyor; sayfalar bunu kullanıcıya belirtir
    return "Hafta Sonu" if (an or simdi()).weekday() >= 5 else "Hafta İçi"


def hat_durak_tum():
    """(hat_id, durak_id, durak_sirasi): yön verisi + yalnızca orada olmayan eski kayıtlar."""
    yon = (select(HatYonu.hat_id, HatYonuDurak.durak_id, HatYonuDurak.durak_sirasi)
           .join(HatYonu, HatYonu.yon_id == HatYonuDurak.yon_id).where(HatYonu.aktif))
    var = (select(HatYonuDurak.id).join(HatYonu, HatYonu.yon_id == HatYonuDurak.yon_id)
           .where(HatYonu.aktif, HatYonu.hat_id == HatDurak.hat_id,
                  HatYonuDurak.durak_id == HatDurak.durak_id).exists())
    eski = select(HatDurak.hat_id, HatDurak.durak_id, HatDurak.durak_sirasi).where(~var)
    return union_all(yon, eski).subquery("hat_durak_tum")


def aktif_hatlar():
    hatlar = db.session.scalars(select(Hat).where(Hat.aktif)).all()
    return sorted(hatlar, key=lambda h: hat_sira_anahtari(h.hat_kodu))


def hat_durak_sayilari():
    t = hat_durak_tum()
    return dict(db.session.execute(
        select(t.c.hat_id, func.count(t.c.durak_id.distinct())).group_by(t.c.hat_id)).all())


def duraklarin_hatlari(durak_idler):
    """{durak_id: [Hat, ...]} — yalnızca aktif hatlar, doğal sırada."""
    if not durak_idler:
        return {}
    t = hat_durak_tum()
    sonuc = defaultdict(list)
    for durak_id, hat in db.session.execute(
            select(t.c.durak_id, Hat).join(Hat, Hat.hat_id == t.c.hat_id)
            .where(t.c.durak_id.in_(durak_idler), Hat.aktif).distinct()):
        sonuc[durak_id].append(hat)
    return {k: sorted(v, key=lambda h: hat_sira_anahtari(h.hat_kodu)) for k, v in sonuc.items()}


def hat_yonleri(hat_id):
    """Hattın yönleri, sıralı duraklarıyla. Yön verisi yoksa eski tek liste kullanılır."""
    yonler = db.session.scalars(select(HatYonu).where(HatYonu.hat_id == hat_id, HatYonu.aktif)).all()
    yonler = sorted(yonler, key=lambda y: ("gidis", "donus", "ring").index(y.yon_tipi))
    duraklar = defaultdict(list)
    for yon_id, sira, durak in db.session.execute(
            select(HatYonuDurak.yon_id, HatYonuDurak.durak_sirasi, Durak)
            .join(Durak, Durak.durak_id == HatYonuDurak.durak_id)
            .where(HatYonuDurak.yon_id.in_([y.yon_id for y in yonler]))
            .order_by(HatYonuDurak.yon_id, HatYonuDurak.durak_sirasi)):
        duraklar[yon_id].append((sira, durak))
    sonuc = [{"tip": y.yon_tipi, "baslik": y.etiket, "guzergah": y.guzergah, "duraklar": duraklar[y.yon_id]}
             for y in yonler if duraklar[y.yon_id]]
    if sonuc:
        return sonuc
    eski = db.session.execute(
        select(HatDurak.durak_sirasi, Durak).join(Durak, Durak.durak_id == HatDurak.durak_id)
        .where(HatDurak.hat_id == hat_id).order_by(HatDurak.durak_sirasi, HatDurak.id)).all()
    return [{"tip": "tum", "baslik": "Tüm duraklar", "guzergah": None, "duraklar": eski}] if eski else []


def harita_yonu(yon):
    """Bir yönü haritaya gömülecek JSON yapısına çevirir."""
    duraklar = [{"id": d.durak_id, "ad": d.durak_adi, "sira": sira, "lat": d.konum[0], "lon": d.konum[1]}
                for sira, d in yon["duraklar"] if d.konum]
    return {"tip": yon["tip"], "baslik": yon["baslik"], "duraklar": duraklar,
            "cizgi": yon["guzergah"] or [[d["lat"], d["lon"]] for d in duraklar],
            "yaklasik": not yon["guzergah"]}


def sefer_tablosu(hat_id):
    """{gün tipi: {yön: [Sefer, ...]}} saat sırasıyla. Cumartesi/Pazar, Hafta Sonu altında."""
    tablo = {g: {y: [] for y in YONLER} for g in GUN_TIPLERI}
    for s in db.session.scalars(select(Sefer).where(Sefer.hat_id == hat_id).order_by(Sefer.saat)):
        gun = "Hafta Sonu" if s.gun_tipi in ("Cumartesi", "Pazar") else s.gun_tipi
        if gun in tablo and s.yon in YONLER:
            tablo[gun][s.yon].append(s)
    return tablo


def siradaki_kalkislar(hat_idler, adet=3, an=None):
    """{(hat_id, yön): [(saat, dakika_sonra), ...]} — bugünün kalan kalkışları."""
    an = an or simdi()
    sonuc = defaultdict(list)
    if not hat_idler:
        return sonuc
    gunler = ["Hafta İçi"] if bugunun_gun_tipi(an) == "Hafta İçi" else \
        ["Hafta Sonu", "Cumartesi" if an.weekday() == 5 else "Pazar"]
    simdiki = an.hour * 60 + an.minute
    for hat_id, yon, saat in db.session.execute(
            select(Sefer.hat_id, Sefer.yon, Sefer.saat)
            .where(Sefer.hat_id.in_(hat_idler), Sefer.gun_tipi.in_(gunler),
                   Sefer.saat >= an.time().replace(second=0, microsecond=0, tzinfo=None))
            .order_by(Sefer.saat)):
        liste = sonuc[hat_id, yon]
        if len(liste) < adet:
            liste.append((saat, saat.hour * 60 + saat.minute - simdiki))
    return sonuc


def durak_ara(sorgu, sinir=None, pasif_dahil=False):
    """Türkçe karakter ve büyük/küçük harf duyarsız durak araması (ad veya kod)."""
    kelimeler = sade(sorgu).split()
    if not kelimeler:
        return []
    bulunan = []
    sorgulanan = select(Durak) if pasif_dahil else select(Durak).where(Durak.aktif)
    for d in db.session.scalars(sorgulanan):
        ad = sade(d.durak_adi)
        if all(k in ad for k in kelimeler) or d.durak_kodu == sorgu.strip():
            bulunan.append((not ad.startswith(kelimeler[0]), len(ad), ad, d.durak_id, d))
    bulunan.sort(key=lambda b: b[:4])
    return [b[-1] for b in bulunan[:sinir]]


def hat_ara(sorgu):
    kelimeler = sade(sorgu).split()
    if not kelimeler:
        return []
    sonuc = []
    for h in aktif_hatlar():
        kod = sade(h.hat_kodu)
        if all(k in f"{kod} {sade(h.hat_adi)}" for k in kelimeler):
            sonuc.append((kod != kelimeler[0], not kod.startswith(kelimeler[0]), h))
    sonuc.sort(key=lambda s: s[:2])
    return [s[-1] for s in sonuc]


def yakin_duraklar(enlem, boylam, adet=10):
    """En yakın duraklar: [(mesafe_m, Durak)]. Kuş uçuşu (haversine) mesafe."""
    def mesafe(lat, lon):
        f1, f2 = math.radians(enlem), math.radians(lat)
        a = (math.sin((f2 - f1) / 2) ** 2
             + math.cos(f1) * math.cos(f2) * math.sin(math.radians(lon - boylam) / 2) ** 2)
        return 6371000 * 2 * math.asin(math.sqrt(min(1, a)))

    satirlar = db.session.execute(
        select(Durak.durak_id, Durak.latitude, Durak.longitude)
        .where(Durak.aktif, Durak.latitude.is_not(None), Durak.longitude.is_not(None)))
    en_yakin = sorted((mesafe(float(lat), float(lon)), i) for i, lat, lon in satirlar)[:adet]
    duraklar = {d.durak_id: d for d in db.session.scalars(
        select(Durak).where(Durak.durak_id.in_([i for _, i in en_yakin])))}
    return [(m, duraklar[i]) for m, i in en_yakin]


def hat_ozeti(hat):
    return {"id": hat.hat_id, "kod": hat.hat_kodu, "ad": guzergah_adi(hat.hat_adi)}
