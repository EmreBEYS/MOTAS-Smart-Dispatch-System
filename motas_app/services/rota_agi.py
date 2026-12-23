"""Rota motorunun bellekteki ağı: hat yönleri, durak sıraları, tahmini süreler,
kalkışlar ve duraklar arası yürüyüş bağlantıları.

Veritabanından bir kez kurulur ve OMUR saniye saklanır. Aynı süreçte yapılan admin
değişiklikleri ağı hemen geçersiz kılar; diğer süreçler en geç OMUR sonunda yenilenir.
"""
import math
import threading
import time
from bisect import bisect_left
from collections import defaultdict
from dataclasses import dataclass, field

from sqlalchemy import event, select

from ..extensions import db
from ..models import YON_ETIKETLERI, Durak, Hat, HatYonu, HatYonuDurak, Sefer

OMUR = 300

# Süre varsayımları. Veride duraklara varış saati yok; süreler mesafeden tahmin edilir.
YOL_KATSAYISI = 1.08          # kuş uçuşu -> yol; 7.300 durak aralığının gerçek çizgilerinden ölçüldü
SEHIR_HIZI = 22 / 3.6         # m/sn, sık duraklı kesim
SEHIRLERARASI_HIZ = 40 / 3.6  # m/sn, durak arası ACIK_YOL metreden uzunsa
ACIK_YOL = 900
DURMA = 15                    # sn, durak başına
YURUME_HIZI = 75              # m/dk
YURUME_KATSAYISI = 1.3
YURUME_SINIRI = 400           # m (kuş uçuşu), aktarma ve durağa yürüme
CIZGI_SAPMASI = 300           # m; durağa bundan uzak çizgi kullanılmaz
GUN = 1440


@dataclass(frozen=True)
class Nokta:
    id: int
    ad: str
    lat: float | None
    lon: float | None
    kod: str = ""


@dataclass
class Desen:
    """Bir hattın bir yönü: durak sırası, ilk duraktan süreler (dk) ve kalkışlar."""
    yon_id: int
    hat_id: int
    hat_kodu: str
    hat_adi: str
    yon: str
    duraklar: list
    sure: list
    kalkislar: dict = field(default_factory=lambda: defaultdict(list))  # {gün tipi: [dk, ...]}


@dataclass
class Ag:
    noktalar: dict   # {durak_id: Nokta}
    desenler: list
    gecen: dict      # {durak_id: [(desen no, sıra), ...]}
    komsular: dict   # {durak_id: [(durak_id, metre), ...]} metre: tahmini yürüme mesafesi
    cizgiler: dict = field(default_factory=dict)  # {yon_id: (çizgi, durak -> nokta no)}; istendikçe dolar


def kus_ucusu(a, b):
    """İki Nokta arası metre (şehir ölçeğinde yeterli düzlem yaklaşımı)."""
    x = math.radians(b.lon - a.lon) * math.cos(math.radians((a.lat + b.lat) / 2))
    return 6371000 * math.hypot(x, math.radians(b.lat - a.lat))


def yurume_dk(metre):
    return metre / YURUME_HIZI


def _sureler(noktalar):
    toplam, sonuc = 0.0, [0.0]
    for a, b in zip(noktalar, noktalar[1:]):
        # Konumu bilinmeyen durak için ortalama durak aralığı varsayılır
        m = (kus_ucusu(a, b) if None not in (a.lat, b.lat) else 400) * YOL_KATSAYISI
        toplam += m / (SEHIRLERARASI_HIZ if m > ACIK_YOL else SEHIR_HIZI) + DURMA
        sonuc.append(toplam / 60)
    return sonuc


def _komsular(noktalar):
    """Izgara ile yakın durak çiftleri; tüm çiftleri karşılaştırmaktan çok daha ucuz."""
    adim = YURUME_SINIRI / 111000
    izgara = defaultdict(list)
    konumlu = [n for n in noktalar if n.lat is not None]
    for n in konumlu:
        izgara[int(n.lat / adim), int(n.lon / adim)].append(n)
    sonuc = {}
    for n in konumlu:
        x, y = int(n.lat / adim), int(n.lon / adim)
        # Boylam dereceleri bu enlemde daha kısa olduğundan yatayda iki hücre bakılır
        sonuc[n.id] = [(k.id, d * YURUME_KATSAYISI)
                       for i in (-1, 0, 1) for j in (-2, -1, 0, 1, 2) for k in izgara.get((x + i, y + j), ())
                       if k.id != n.id and (d := kus_ucusu(n, k)) <= YURUME_SINIRI]
    return sonuc


def _kur():
    noktalar = {i: Nokta(i, ad, float(lat) if lat is not None else None, float(lon) if lon is not None else None, kod)
                for i, kod, ad, lat, lon in db.session.execute(
                    select(Durak.durak_id, Durak.durak_kodu, Durak.durak_adi, Durak.latitude, Durak.longitude)
                    .where(Durak.aktif))}

    kalkislar = defaultdict(lambda: defaultdict(set))
    for hat_id, yon, gun, saat in db.session.execute(select(Sefer.hat_id, Sefer.yon, Sefer.gun_tipi, Sefer.saat)):
        kalkislar[hat_id, yon][gun].add(saat.hour * 60 + saat.minute)

    siralar = defaultdict(list)
    for yon_id, durak_id in db.session.execute(
            select(HatYonuDurak.yon_id, HatYonuDurak.durak_id).order_by(HatYonuDurak.yon_id, HatYonuDurak.durak_sirasi)):
        if durak_id in noktalar:
            siralar[yon_id].append(durak_id)

    desenler, gecen = [], defaultdict(list)
    for yon_id, tip, hat_id, kod, ad in db.session.execute(
            select(HatYonu.yon_id, HatYonu.yon_tipi, Hat.hat_id, Hat.hat_kodu, Hat.hat_adi)
            .join(Hat, Hat.hat_id == HatYonu.hat_id).where(Hat.aktif, HatYonu.aktif).order_by(HatYonu.yon_id)):
        sira = siralar[yon_id]
        if len(sira) < 2:
            continue
        # "ring": başladığı yere dönen tur; kalkışları Gidiş altında kayıtlı
        yon = "Dönüş" if tip == "donus" else "Gidiş"
        d = Desen(yon_id, hat_id, kod, ad, YON_ETIKETLERI[tip] if tip != "ring" else "Tur", sira,
                  _sureler([noktalar[i] for i in sira]))
        for gun, saatler in kalkislar[hat_id, yon].items():
            d.kalkislar[gun] = sorted(saatler)
        for i, durak_id in enumerate(sira):
            gecen[durak_id].append((len(desenler), i))
        desenler.append(d)
    return Ag(noktalar, desenler, dict(gecen), _komsular(noktalar.values()))


# ---------------------------------------------------------------- güzergâh çizgisi

def _cizgide_yerler(cizgi, noktalar):
    """(toplam sapma, her durağın çizgi üzerindeki nokta numarası). Numaralar hiç geri gitmez ve
    toplam sapma en azdır; aynı caddeden gidip dönen hatlarda da doğru taraf bulunur."""
    onceki, geri = [0.0] * len(cizgi), []
    for n in noktalar:
        en_az, en_az_i, simdiki, iz = float("inf"), 0, [], []
        for i, (lat, lon) in enumerate(cizgi):
            if onceki[i] < en_az:
                en_az, en_az_i = onceki[i], i
            simdiki.append(en_az + math.hypot(lat - n.lat, (lon - n.lon) * 0.784))
            iz.append(en_az_i)
        geri.append(iz)
        onceki = simdiki
    yer = min(range(len(cizgi)), key=onceki.__getitem__)
    sapma, yerler = onceki[yer], [yer]
    for iz in reversed(geri[1:]):
        yer = iz[yer]
        yerler.append(yer)
    return sapma, yerler[::-1]


def guzergah_parcasi(desen, bin_sira, in_sira):
    """İki durak arasındaki yol: [[enlem, boylam], ...]. Çizgi yoksa duraklar birleştirilir."""
    a = ag()
    if desen.yon_id not in a.cizgiler:
        konumlu = [i for i, d in enumerate(desen.duraklar) if a.noktalar[d].lat is not None]
        noktalar = [a.noktalar[desen.duraklar[i]] for i in konumlu]
        # Kaynakta bazı hatların gidiş/dönüş çizgileri yer değiştirmiş; duraklara en iyi uyan alınır
        adaylar = [(*_cizgide_yerler(c, noktalar), c) for c in db.session.scalars(
            select(HatYonu.guzergah).where(HatYonu.hat_id == desen.hat_id, HatYonu.aktif)) if c and noktalar]
        _, yerler, cizgi = min(adaylar, key=lambda x: x[0], default=(0, [], None))
        a.cizgiler[desen.yon_id] = (cizgi, {i: y for i, y, n in zip(konumlu, yerler, noktalar)
                                            if kus_ucusu(Nokta(0, "", *cizgi[y]), n) <= CIZGI_SAPMASI})
    cizgi, yerler = a.cizgiler[desen.yon_id]
    uclar = [[n.lat, n.lon] for i in (bin_sira, in_sira) if (n := a.noktalar[desen.duraklar[i]]).lat is not None]
    if bin_sira in yerler and in_sira in yerler and yerler[in_sira] > yerler[bin_sira]:
        return [uclar[0], *cizgi[yerler[bin_sira]:yerler[in_sira] + 1], uclar[1]]
    return [[n.lat, n.lon] for d in desen.duraklar[bin_sira:in_sira + 1] if (n := a.noktalar[d]).lat is not None]


# ---------------------------------------------------------------- önbellek

_kilit = threading.Lock()
_ag, _bitis = None, 0.0


def ag():
    global _ag, _bitis
    with _kilit:
        if _ag is None or time.monotonic() >= _bitis:
            _ag, _bitis = _kur(), time.monotonic() + OMUR
        return _ag


def sifirla():
    global _ag
    with _kilit:
        _ag = None


@event.listens_for(db.session, "after_flush")
def _degisti(oturum, _baglam):
    if any(isinstance(n, (Hat, Durak, HatYonu, HatYonuDurak, Sefer))
           for kume in (oturum.new, oturum.dirty, oturum.deleted) for n in kume):
        oturum.info["ag_degisti"] = True


@event.listens_for(db.session, "after_commit")
def _kaydedildi(oturum):
    if oturum.info.pop("ag_degisti", False):
        sifirla()


# ---------------------------------------------------------------- kalkış takvimi

def _gun_tipleri(hafta_gunu):
    return ("Hafta İçi",) if hafta_gunu < 5 else ("Hafta Sonu", "Cumartesi" if hafta_gunu == 5 else "Pazar")


class Takvim:
    """Sorgu gününe göre kalkışlar. Dakikalar sorgu gününün 00:00'ından sayılır:
    dün geceden süren seferler eksi, yarınkiler 1440 ve üzeri değer alır."""

    def __init__(self, hafta_gunu):
        self._gunler = [(kay * GUN, _gun_tipleri((hafta_gunu + kay) % 7)) for kay in (-1, 0, 1)]
        self._bellek = {}

    def kalkislar(self, desen):
        liste = self._bellek.get(desen.yon_id)
        if liste is None:
            liste = self._bellek[desen.yon_id] = sorted(
                {kay + dk for kay, tipler in self._gunler for tip in tipler for dk in desen.kalkislar.get(tip, ())})
        return liste

    def sonraki(self, desen, sira, hazir):
        """`sira` numaralı durağa `hazir` dakikasından önce gelmeyen ilk seferin kalkışı."""
        liste = self.kalkislar(desen)
        i = bisect_left(liste, hazir - desen.sure[sira])
        return liste[i] if i < len(liste) else None

    def en_gec(self, desen, sira, sinir):
        """`sira` numaralı durağa en geç `sinir` dakikasında varan son seferin kalkışı."""
        liste = self.kalkislar(desen)
        i = bisect_left(liste, sinir - desen.sure[sira] + 1e-6) - 1
        return liste[i] if i >= 0 else None
