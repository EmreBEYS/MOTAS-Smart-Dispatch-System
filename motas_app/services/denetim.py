"""Admin işlemlerinin denetim kaydı.

Admin blueprint'i her istekte g.denetle = True yapar; o istekte ORM ile yapılan
tüm ekleme/güncelleme/silmeler aynı transaction içinde kayda geçer. İşlem geri
alınırsa kaydı da geri alınır.
"""
from datetime import date, datetime, time
from decimal import Decimal

from flask import g, has_request_context
from sqlalchemy import event, insert, inspect

from ..extensions import db
from ..models import DenetimKaydi

# Değeri kayda yazılmayan alanlar: yalnızca "değişti" bilgisi tutulur
GIZLI = {"password_hash", "telefon", "email", "ehliyet_no", "mesaj", "ad_soyad", "admin_notu", "aciklama"}


def _sade(alan, deger):
    if alan in GIZLI:
        return "(gizli)" if deger not in (None, "") else None
    if isinstance(deger, (datetime, date, time)):
        return deger.isoformat()
    if isinstance(deger, Decimal):
        return float(deger)
    if isinstance(deger, str):
        return deger[:200]
    return deger


def _degisiklikler(nesne, islem):
    fark = {}
    for ozellik in inspect(nesne).mapper.column_attrs:
        alan = ozellik.key
        gecmis = inspect(nesne).attrs[alan].history
        if islem == "guncelleme":
            if gecmis.has_changes():
                eski = gecmis.deleted[0] if gecmis.deleted else None
                yeni = gecmis.added[0] if gecmis.added else None
                if eski != yeni:
                    fark[alan] = [_sade(alan, eski), _sade(alan, yeni)]
        elif (deger := nesne.__dict__.get(alan)) is not None:
            fark[alan] = _sade(alan, deger)
    return fark


def _satir(islem, varlik, varlik_id=None, varlik_adi=None, degisiklik=None):
    return {"user_id": g.kullanici.user_id, "user_email": g.kullanici.email, "islem": islem,
            "varlik": varlik, "varlik_id": varlik_id, "varlik_adi": (varlik_adi or "")[:200] or None,
            "degisiklik": degisiklik}


def toplu_kaydet(session, varlik, aciklama, degisiklik):
    """ORM birim-iş akışından geçmeyen toplu güncellemeler için tek kayıt."""
    session.execute(insert(DenetimKaydi), [_satir("toplu", varlik, None, aciklama, degisiklik)])


def _flush_sonrasi(session, _baglam):
    if not (has_request_context() and g.get("denetle") and g.get("kullanici")):
        return
    satirlar = []
    for islem, nesneler in (("ekleme", session.new), ("guncelleme", session.dirty), ("silme", session.deleted)):
        for n in nesneler:
            if isinstance(n, DenetimKaydi):
                continue
            fark = _degisiklikler(n, islem)
            if islem == "guncelleme" and not fark:
                continue
            satirlar.append(_satir(islem, n.__tablename__, inspect(n).mapper.primary_key_from_instance(n)[0],
                                   str(n), fark))
    if satirlar:
        session.execute(insert(DenetimKaydi.__table__), satirlar)


event.listen(db.session, "after_flush", _flush_sonrasi)
