"""Direkt hat bulucu: biniş durağı, iniş durağından önce gelen hat yönleri.

Aktarmalı rota Faz 5'te eklenecek; bu modülün `direkt_rotalar` sözleşmesi
(liste halinde Rota) o aşamada da korunabilir.
"""
from collections import defaultdict
from dataclasses import dataclass, field

from sqlalchemy import select

from ..extensions import db
from ..models import YON_ETIKETLERI, Durak, Hat, HatDurak, HatYonu, HatYonuDurak
from .ulasim import durak_ara, siradaki_kalkislar


@dataclass
class Rota:
    hat: Hat
    yon: str | None          # "Gidiş" / "Dönüş"; None: yön bilgisi yok
    binis: Durak
    inis: Durak
    durak_sayisi: int
    yon_kesin: bool = True
    kalkislar: list = field(default_factory=list)  # [(saat, dakika_sonra)]


def _en_kisa_cift(satirlar, binisler, inisler, yonlu):
    """Sıralı durak listesinde biniş->iniş arası en az duraklı çifti bulur."""
    en_iyi = None
    binis_sira = [(s, d) for s, d in satirlar if d in binisler]
    inis_sira = [(s, d) for s, d in satirlar if d in inisler]
    for s1, d1 in binis_sira:
        for s2, d2 in inis_sira:
            fark = s2 - s1 if yonlu else abs(s2 - s1)
            if d1 != d2 and fark > 0 and (en_iyi is None or fark < en_iyi[0]):
                en_iyi = (fark, d1, d2)
    return en_iyi


def direkt_rotalar(nereden, nereye, sinir=8):
    """(rotalar, biniş eşleşti mi, iniş eşleşti mi) döndürür."""
    binisler = {d.durak_id: d for d in durak_ara(nereden)}
    inisler = {d.durak_id: d for d in durak_ara(nereye)}
    if not binisler or not inisler:
        return [], bool(binisler), bool(inisler)
    ilgili = binisler.keys() | inisler.keys()

    gruplar = defaultdict(list)
    for hat_id, tip, sira, durak_id in db.session.execute(
            select(HatYonu.hat_id, HatYonu.yon_tipi, HatYonuDurak.durak_sirasi, HatYonuDurak.durak_id)
            .join(HatYonu, HatYonu.yon_id == HatYonuDurak.yon_id)
            .where(HatYonu.aktif, HatYonuDurak.durak_id.in_(ilgili))):
        gruplar[hat_id, tip].append((sira, durak_id))
    # Yön verisi olmayan hatlar eski listeden, yön belirtilmeden önerilir
    yonlu_hatlar = select(HatYonu.hat_id).where(HatYonu.aktif)
    for hat_id, sira, durak_id in db.session.execute(
            select(HatDurak.hat_id, HatDurak.durak_sirasi, HatDurak.durak_id)
            .where(HatDurak.durak_id.in_(ilgili), HatDurak.hat_id.not_in(yonlu_hatlar))):
        gruplar[hat_id, None].append((sira, durak_id))

    en_iyiler = {}
    for (hat_id, tip), satirlar in gruplar.items():
        cift = _en_kisa_cift(satirlar, binisler, inisler, tip is not None)
        if cift and (hat_id not in en_iyiler or cift[0] < en_iyiler[hat_id][0][0]):
            en_iyiler[hat_id] = (cift, tip)

    hatlar = {h.hat_id: h for h in db.session.scalars(
        select(Hat).where(Hat.hat_id.in_(en_iyiler), Hat.aktif))}
    kalkislar = siradaki_kalkislar(list(hatlar))
    rotalar = []
    for hat_id, hat in hatlar.items():
        (fark, d1, d2), tip = en_iyiler[hat_id]
        yon = "Gidiş" if tip == "ring" else YON_ETIKETLERI.get(tip)
        rotalar.append(Rota(hat, yon, binisler[d1], inisler[d2], fark, tip is not None,
                            kalkislar[hat_id, yon] if yon else []))
    # Bugün seferi kalanlar önce, sonra az duraklı olanlar
    rotalar.sort(key=lambda r: (not r.kalkislar, r.durak_sayisi, r.hat.hat_kodu))
    return rotalar[:sinir], True, True
