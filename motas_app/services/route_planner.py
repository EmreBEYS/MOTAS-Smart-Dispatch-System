"""Rota motoru: en az aktarmalı ve en erken varışlı yolculuklar.

Yöntem RAPTOR'dır (Delling vd.): her turda bir araca daha binilir; böylece her
aktarma sayısı için en erken varış ayrı ayrı bulunur. Güzergâhı yalnızca bu modül
üretir; yapay zekâ en fazla burada bulunan sonucu anlatır.
"""
import math
import re
from collections import defaultdict
from dataclasses import dataclass, field

from sqlalchemy import select

from ..extensions import db
from ..metin import sade, tr_baslik
from ..models import Durak, Hat, HatDurak, HatYonu
from .rota_agi import Nokta, Takvim, ag, guzergah_parcasi, kus_ucusu, yurume_dk
from .ulasim import durak_ara, simdi

EN_COK_ARAC = 3            # 2 aktarma
AKTARMA_PAYI = 4           # dk; süreler tahmini olduğu için güvenlik payı
AKTARMA_KAZANCI = 8        # dk; her fazla aktarma en az bu kadar erken varış sağlamalı
YURUYEREK_SINIR = 1200     # m; bundan yakınsa yürüyüş de önerilir
EN_COK_SECENEK = 6
GENEL_AD_SINIRI = 6        # bu kadardan çok farklı yere uyan yazı "çok genel"dir
AYNI_YER_SINIRI = 800      # m; aynı adlı duraklar bundan uzaksa farklı yerlerdir
NUMARALI_SINIR = 2500      # m; 'Tecde 1, Tecde 2, ...' gibi bir dizide ardışık duraklar için
SIRALAMALAR = {"hizli": "En erken varış", "aktarma": "En az aktarma", "yurume": "En az yürüme"}


# ---------------------------------------------------------------- sonuç yapısı

@dataclass
class Bacak:
    tur: str                      # "yuru" | "otobus"
    bas: Nokta
    bit: Nokta
    basla: float                  # sorgu gününün 00:00'ından dakika
    bitir: float
    mesafe: int = 0               # yürüyüşte metre
    desen: object = None
    bin_sira: int = 0
    in_sira: int = 0
    ilk_kalkis: int = 0           # hattın ilk durağından tarifeli kalkış
    cizgi: list = field(default_factory=list)

    @property
    def durak_sayisi(self):
        return self.in_sira - self.bin_sira

    @property
    def ara_duraklar(self):
        noktalar = ag().noktalar
        return [noktalar[i] for i in self.desen.duraklar[self.bin_sira + 1:self.in_sira]]


@dataclass
class Secenek:
    bacaklar: list

    @property
    def otobusler(self):
        return [b for b in self.bacaklar if b.tur == "otobus"]

    @property
    def aktarma(self):
        return max(0, len(self.otobusler) - 1)

    @property
    def kalkis(self):
        return self.bacaklar[0].basla

    @property
    def varis(self):
        return self.bacaklar[-1].bitir

    @property
    def sure(self):
        """Ekranda yazan kalkış (aşağı) ve varış (yukarı) saatleri arasındaki dakika."""
        return math.ceil(self.varis) - math.floor(self.kalkis)

    @property
    def yuruyus(self):
        return sum(b.mesafe for b in self.bacaklar)


@dataclass
class Eslesme:
    """Kullanıcının yazdığı yerin karşılık geldiği duraklar."""
    metin: str
    duraklar: set
    adlar: list = field(default_factory=list)  # birden çok yer eşleştiyse seçim için
    genel: bool = False


@dataclass
class Sonuc:
    nereden: Eslesme
    nereye: Eslesme
    an: object                    # aramanın yapıldığı datetime
    secenekler: list = field(default_factory=list)
    hatsiz: list = field(default_factory=list)   # güncel güzergâhların uğramadığı yerler (Eslesme)
    saatsiz: list = field(default_factory=list)  # [(Hat, biniş adı, iniş adı)] tarifesi/yönü eksik hatlar

    @property
    def ayni_yer(self):
        return bool(self.nereden.duraklar & self.nereye.duraklar)

    @property
    def sorun(self):
        """Arama yapılamadıysa sorunlu Eslesme."""
        return next((e for e in (self.nereden, self.nereye) if not e.duraklar or e.genel), None)


# ---------------------------------------------------------------- yer eşleme

_KODLU_RE = re.compile(r"^(.*?)\s*\((\w{1,20})\)\s*$")

def _kok_ad(ad):
    """'HASTANE CAD. 2' ve 'HASTANE CAD. 1' aynı yer sayılır."""
    kelimeler = sade(ad).split()
    while len(kelimeler) > 1 and (kelimeler[-1].isdigit() or kelimeler[-1] == "duragi"):
        kelimeler.pop()
    return " ".join(kelimeler)


def ayri_yerler(noktalar, sinir=AYNI_YER_SINIRI):
    """Aynı adlı durakları konuma göre kümeler: karşılıklı duraklar tek yer, başka köydeki ayrı yer."""
    kumeler = []
    for n in noktalar:
        uyan = [k for k in kumeler if n.lat is None or any(
            m.lat is None or kus_ucusu(n, m) <= sinir for m in k)]
        kumeler = [k for k in kumeler if k not in uyan] + [sum(uyan, []) + [n]]
    return kumeler


def kodlu_ad(nokta):
    return f"{tr_baslik(nokta.ad)} ({nokta.kod})"


def yer_esle(metin):
    """Yazılan adı duraklara eşler. Önce kod, sonra tam ad, sonra ada göre arama."""
    noktalar = ag().noktalar
    kodlu = _KODLU_RE.match(metin)
    bulunan = [noktalar[d.durak_id] for d in durak_ara(kodlu[1] if kodlu else metin) if d.durak_id in noktalar]
    aranan, kok = sade(kodlu[1] if kodlu else metin), _kok_ad(kodlu[1] if kodlu else metin)
    tam = [n for n in bulunan if sade(n.ad) == aranan or n.kod == metin.strip()]
    kumeler = ayri_yerler(tam)
    if not tam:
        tam = [n for n in bulunan if _kok_ad(n.ad) == kok]
        kumeler = ayri_yerler(tam, NUMARALI_SINIR)
    if kodlu:
        kumeler = [k for k in kumeler if any(n.kod == kodlu[2] for n in k)] or kumeler
    if len(kumeler) == 1:
        return Eslesme(metin, {n.id for n in kumeler[0]})
    if kumeler:
        return Eslesme(metin, {n.id for n in tam}, [kodlu_ad(k[0]) for k in kumeler[:8]], genel=True)
    yerler = {}
    for n in bulunan:
        yerler.setdefault(_kok_ad(n.ad), tr_baslik(n.ad))
    adlar = list(yerler.values())
    return Eslesme(metin, {n.id for n in bulunan}, adlar[:8] if len(adlar) > 1 else [], len(adlar) > GENEL_AD_SINIRI)


def _erisim(duraklar):
    """{durak_id: (yürüme metresi, yola çıkılan/varılan durak)}: eşleşenler + yürüme mesafesindekiler."""
    a = ag()
    sonuc = {d: (0.0, d) for d in duraklar}
    for d in duraklar:
        for komsu, m in a.komsular.get(d, ()):
            if komsu not in sonuc or m < sonuc[komsu][0]:
                sonuc[komsu] = (m, d)
    return sonuc


# ---------------------------------------------------------------- arama

def _raptor(takvim, basla, kaynak, hedef, yasak=frozenset()):
    """Her araç sayısı için en erken varan yolculuk: [Secenek, ...] (aktarma artar, varış erkene gelir)."""
    a = ag()
    # Tur başına iki tablo: araçla ve yürüyerek ulaşma. Ayrı tutulur ki yol geri izlenebilsin.
    arac, yaya = [{}], [{d: (basla + yurume_dk(m), None) for d, (m, _) in kaynak.items()}]
    # Araçla varış yalnızca daha erken bir araçlı varışla elenir: yürüyerek gelinen
    # duraktan yeniden yürünmez, araçtan inince ise yürünebilir.
    en_iyi = {d: t for d, (t, _) in yaya[0].items()}
    en_iyi_arac = {}
    isaretli = set(en_iyi)
    hedef_en_iyi = float("inf")
    bulunan = []

    for tur in range(1, EN_COK_ARAC + 1):
        pay = AKTARMA_PAYI if tur > 1 else 0
        onceki_yaya, onceki_arac = yaya[tur - 1], arac[tur - 1]

        def hazir(d):
            t = min(onceki_yaya.get(d, (float("inf"),))[0], onceki_arac.get(d, (float("inf"),))[0])
            return t + pay

        kuyruk = {}
        for d in isaretli:
            for no, sira in a.gecen.get(d, ()):
                if a.desenler[no].hat_id not in yasak and sira < kuyruk.get(no, 1 << 30):
                    kuyruk[no] = sira

        yeni_arac, isaretli = {}, set()
        for no, ilk in kuyruk.items():
            desen = a.desenler[no]
            sefer = bin_sira = None
            for sira in range(ilk, len(desen.duraklar)):
                d, sure = desen.duraklar[sira], desen.sure[sira]
                if sefer is not None:
                    varis = sefer + sure
                    if varis < min(en_iyi_arac.get(d, float("inf")), hedef_en_iyi):
                        yeni_arac[d] = (varis, (no, bin_sira, sira))
                        en_iyi_arac[d] = varis
                        en_iyi[d] = min(varis, en_iyi.get(d, varis))
                        isaretli.add(d)
                        if d in hedef:
                            hedef_en_iyi = min(hedef_en_iyi, varis + yurume_dk(hedef[d][0]))
                h = hazir(d)
                if h < float("inf") and (sefer is None or h < sefer + sure):
                    s = takvim.sonraki(desen, sira, h)
                    if s is not None and (sefer is None or s < sefer):
                        sefer, bin_sira = s, sira

        yeni_yaya = {}
        for d in list(isaretli):
            for komsu, m in a.komsular.get(d, ()):
                t = yeni_arac[d][0] + yurume_dk(m)
                if t < min(en_iyi.get(komsu, float("inf")), hedef_en_iyi):
                    yeni_yaya[komsu] = (t, (d, m))
                    en_iyi[komsu] = t
                    isaretli.add(komsu)
        arac.append(yeni_arac)
        yaya.append(yeni_yaya)

        varislar = [(yeni_arac[d][0] + yurume_dk(m), m, d) for d, (m, _) in hedef.items() if d in yeni_arac]
        if varislar:
            _, _, son = min(varislar)
            bulunan.append(_geri_izle(takvim, arac, yaya, tur, son, kaynak, hedef))
        if not isaretli:
            break
    return bulunan


def _geri_izle(takvim, arac, yaya, tur, d, kaynak, hedef):
    """Son inilen duraktan başa giderek (desen, biniş sırası, iniş sırası) listesini çıkarır."""
    yolcu = []
    son = d
    while tur > 0:
        no, bin_sira, in_sira = arac[tur][d][1]
        yolcu.append((ag().desenler[no], bin_sira, in_sira))
        d = yolcu[-1][0].duraklar[bin_sira]
        tur -= 1
        if tur > 0:
            y, r = yaya[tur].get(d), arac[tur].get(d)
            if r is None or (y is not None and y[0] < r[0]):
                d = y[1][0]
    yolcu.reverse()
    return _yolculuk_kur(takvim, yolcu, kaynak, hedef, son, yaya[0])


def _yolculuk_kur(takvim, araclar, kaynak, hedef, son, baslangic):
    """Araç dizisini saatli bacaklara çevirir ve gereksiz beklemeyi baştan kısaltır."""
    a = ag()
    adet = len(araclar)
    ilk = araclar[0][0].duraklar[araclar[0][1]]
    aralar = [_aktarma_metresi(araclar[i], araclar[i + 1]) for i in range(adet - 1)]

    # İleri: her araç için yakalanabilen ilk sefer
    seferler, t = [], baslangic[ilk][0]
    for i, (desen, b, s) in enumerate(araclar):
        kalkis = takvim.sonraki(desen, b, t)
        if kalkis is None:
            return None
        seferler.append(kalkis)
        t = kalkis + desen.sure[s] + (yurume_dk(aralar[i]) + AKTARMA_PAYI if i < adet - 1 else 0)
    # Geri: sonraki aracı kaçırmadan binilebilecek en geç sefer (durakta boşuna beklenmez)
    for i in range(adet - 2, -1, -1):
        sonraki_desen, sonraki_bin, _ = araclar[i + 1]
        sinir = seferler[i + 1] + sonraki_desen.sure[sonraki_bin] - AKTARMA_PAYI - yurume_dk(aralar[i])
        gec = takvim.en_gec(araclar[i][0], araclar[i][2], sinir)
        if gec is not None and gec > seferler[i]:
            seferler[i] = gec

    bacaklar = []
    metre, cikis = kaynak[ilk]
    binis = seferler[0] + araclar[0][0].sure[araclar[0][1]]
    if metre:
        bacaklar.append(_yuru(a.noktalar[cikis], a.noktalar[ilk], binis - yurume_dk(metre), metre))
    for i, (desen, b, s) in enumerate(araclar):
        bas, bit = a.noktalar[desen.duraklar[b]], a.noktalar[desen.duraklar[s]]
        bacaklar.append(Bacak("otobus", bas, bit, seferler[i] + desen.sure[b], seferler[i] + desen.sure[s],
                              desen=desen, bin_sira=b, in_sira=s, ilk_kalkis=seferler[i]))
        if i < adet - 1 and aralar[i]:
            sonraki = araclar[i + 1]
            bacaklar.append(_yuru(bit, a.noktalar[sonraki[0].duraklar[sonraki[1]]], bacaklar[-1].bitir, aralar[i]))
    metre, varis = hedef[son]
    if metre:
        bacaklar.append(_yuru(a.noktalar[son], a.noktalar[varis], bacaklar[-1].bitir, metre))
    return Secenek(bacaklar)


def _aktarma_metresi(once, sonra):
    """Aktarmada inilen ve binilen durak arasındaki yürüyüş (aynı duraksa 0)."""
    inilen, binilen = once[0].duraklar[once[2]], sonra[0].duraklar[sonra[1]]
    return 0 if inilen == binilen else dict(ag().komsular[inilen])[binilen]


def _yuru(bas, bit, basla, metre):
    return Bacak("yuru", bas, bit, basla, basla + yurume_dk(metre), mesafe=round(metre),
                 cizgi=[[bas.lat, bas.lon], [bit.lat, bit.lon]])


def _direktler(takvim, basla, kaynak, hedef):
    """Aktarmasız her hat için en erken varan yolculuk."""
    a = ag()
    adaylar = defaultdict(lambda: ([], []))
    for tablo, yer in ((kaynak, 0), (hedef, 1)):
        for d in tablo:
            for no, sira in a.gecen.get(d, ()):
                adaylar[no][yer].append((sira, d))
    en_iyi = {}
    for no, (binisler, inisler) in adaylar.items():
        desen = a.desenler[no]
        for b, bd in binisler:
            ilerideki = [(s, sd) for s, sd in inisler if s > b]
            if not ilerideki:
                continue
            kalkis = takvim.sonraki(desen, b, basla + yurume_dk(kaynak[bd][0]))
            if kalkis is None:
                continue
            for s, sd in ilerideki:
                varis = kalkis + desen.sure[s] + yurume_dk(hedef[sd][0])
                # Aynı sefer yakalanıyorsa az yürünen binişi seç
                anahtar = (round(varis), kaynak[bd][0] + hedef[sd][0])
                if desen.hat_id not in en_iyi or anahtar < en_iyi[desen.hat_id][0]:
                    en_iyi[desen.hat_id] = (anahtar, desen, b, s, sd)
    baslangic = {d: (basla + yurume_dk(m), None) for d, (m, _) in kaynak.items()}
    return [_yolculuk_kur(takvim, [(desen, b, s)], kaynak, hedef, sd, baslangic)
            for _, desen, b, s, sd in en_iyi.values()]


def _yuruyus_secenegi(basla, kaynaklar, hedefler):
    noktalar = ag().noktalar
    ciftler = [(kus_ucusu(noktalar[x], noktalar[y]), x, y) for x in kaynaklar for y in hedefler
               if x != y and noktalar[x].lat is not None and noktalar[y].lat is not None]
    if not ciftler:
        return None
    m, x, y = min(ciftler)
    if m > YURUYEREK_SINIR:
        return None
    return Secenek([_yuru(noktalar[x], noktalar[y], basla, m * 1.3)])


def _saatsiz_hatlar(nereden, nereye, haric):
    """Tarifesi veya yön verisi eksik olduğu için saatli aramaya giremeyen direkt hatlar."""
    a = ag()
    bulunan = {}
    for desen in a.desenler:
        if desen.hat_id not in haric and not any(desen.kalkislar.values()):
            sira = {d: i for i, d in enumerate(desen.duraklar)}
            ciftler = [(sira[y] - sira[x], x, y) for x in nereden for y in nereye
                       if x in sira and y in sira and sira[y] > sira[x]]
            if ciftler:
                bulunan[desen.hat_id] = min(ciftler)[1:]
    yonsuz = defaultdict(dict)
    for hat_id, durak_id in db.session.execute(
            select(HatDurak.hat_id, HatDurak.durak_id)
            .where(HatDurak.durak_id.in_(nereden | nereye),
                   HatDurak.hat_id.not_in(select(HatYonu.hat_id).where(HatYonu.aktif)))):
        for yer, kume in (("bin", nereden), ("in", nereye)):
            if durak_id in kume:
                yonsuz[hat_id][yer] = durak_id
    for hat_id, c in yonsuz.items():
        if len(c) == 2 and c["bin"] != c["in"] and hat_id not in haric:
            bulunan[hat_id] = (c["bin"], c["in"])
    hatlar = db.session.scalars(select(Hat).where(Hat.hat_id.in_(bulunan), Hat.aktif)).all() if bulunan else []
    return [(h, a.noktalar[bulunan[h.hat_id][0]].ad, a.noktalar[bulunan[h.hat_id][1]].ad) for h in hatlar]


def _sirala(secenekler, siralama):
    anahtar = {
        "hizli": lambda s: (round(s.varis), s.aktarma, s.yuruyus),
        "aktarma": lambda s: (s.aktarma, round(s.varis), s.yuruyus),
        "yurume": lambda s: (s.yuruyus, round(s.varis), s.aktarma),
    }[siralama]
    return sorted(secenekler, key=anahtar)


def _cizgileri_ekle(secenekler):
    """Yalnızca gösterilecek yolculukların güzergâh parçalarını ekler."""
    for b in (b for s in secenekler for b in s.otobusler):
        b.cizgi = guzergah_parcasi(b.desen, b.bin_sira, b.in_sira)


def rota_bul(nereden, nereye, an=None, siralama="hizli"):
    """Ana giriş noktası. `an`: Europe/Istanbul saatli datetime (varsayılan: şimdi)."""
    an = an or simdi()
    sonuc = Sonuc(yer_esle(nereden), yer_esle(nereye), an)
    if sonuc.sorun:
        return sonuc
    bas_duraklar, son_duraklar = sonuc.nereden.duraklar, sonuc.nereye.duraklar
    if sonuc.ayni_yer:
        return sonuc

    basla = an.hour * 60 + an.minute
    takvim = Takvim(an.weekday())
    kaynak, hedef = _erisim(bas_duraklar), _erisim(son_duraklar)

    gecen = ag().gecen
    sonuc.hatsiz = [e for e, tablo in ((sonuc.nereden, kaynak), (sonuc.nereye, hedef))
                    if not any(d in gecen for d in tablo)]

    direkt = [s for s in _direktler(takvim, basla, kaynak, hedef) if s]
    en_erken_direkt = min((s.varis for s in direkt), default=float("inf"))

    # Aktarmalı seçenekler: her denemede öncekinin ilk hattı dışlanır ki seçenekler çeşitlensin
    aktarmali, yasak = [], set()
    for _ in range(3):
        yeni = [s for s in _raptor(takvim, basla, kaynak, hedef, yasak) if s and s.aktarma
                and s.varis <= en_erken_direkt - AKTARMA_KAZANCI]
        if not yeni:
            break
        aktarmali += yeni
        yasak.add(yeni[-1].otobusler[0].desen.hat_id)

    hepsi, gorulen = [], set()
    for s in direkt + aktarmali:
        imza = tuple(b.desen.hat_id for b in s.otobusler)
        if imza not in gorulen:
            gorulen.add(imza)
            hepsi.append(s)
    # Daha az aktarmayla neredeyse aynı saatte varılıyorsa fazla aktarma önerilmez
    hepsi = [s for s in hepsi if not any(
        o.aktarma < s.aktarma and o.varis <= s.varis + AKTARMA_KAZANCI for o in hepsi)]
    if hepsi:
        # En iyi seçenekten çok geç varanlar listeyi kalabalıklaştırmasın
        sinir = min(s.varis for s in hepsi) + 90
        yakin = [s for s in hepsi if s.varis <= sinir]
        hepsi = yakin + sorted((s for s in hepsi if s.varis > sinir and not s.aktarma), key=lambda s: s.varis)[:1]
    yuru = _yuruyus_secenegi(basla, bas_duraklar, son_duraklar)
    if yuru:
        hepsi.append(yuru)

    en_iyiler = _sirala(hepsi, "hizli")[:EN_COK_SECENEK]
    # En az aktarmalı yol, daha geç varsa da listede kalsın
    az = _sirala([s for s in hepsi if s.otobusler], "aktarma")[:1]
    secili = en_iyiler + [s for s in az if s not in en_iyiler]
    sonuc.secenekler = _sirala(secili, siralama)
    sonuc.saatsiz = _saatsiz_hatlar(bas_duraklar, son_duraklar,
                                    {b.desen.hat_id for s in direkt for b in s.otobusler})
    _cizgileri_ekle(sonuc.secenekler)
    return sonuc
