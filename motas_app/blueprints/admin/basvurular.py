from flask import redirect, render_template, request, url_for
from sqlalchemy import select

from ...extensions import db
from ...forms import BasvuruDurumForm, KayipDurumForm
from ...models import BASVURU_DURUMLARI, BASVURU_TURLERI, KayipEsya, SikayetTalep
from . import bp
from .ortak import SAYFA_BOYU, bul_404, kaydet, sayfa_no, sil


def _secili(alan, izinli):
    deger = request.args.get(alan, "")
    return deger if deger in izinli else ""


# ---------------------------------------------------------------- Şikâyet / talep

@bp.get("/sikayet-talep")
def sikayet_talep():
    return redirect(url_for("admin.sikayet_talepler"))


@bp.get("/sikayet-talepler")
def sikayet_talepler():
    tur, durum = _secili("tur", BASVURU_TURLERI), _secili("durum", BASVURU_DURUMLARI)
    sorgu = select(SikayetTalep).order_by(SikayetTalep.created_at.desc(), SikayetTalep.id.desc())
    if tur:
        sorgu = sorgu.where(SikayetTalep.basvuru_turu == tur)
    if durum:
        sorgu = sorgu.where(SikayetTalep.durum == durum)
    return render_template("admin/sikayet_talepler.html", active_page="sikayet_talep", tur=tur, durum=durum,
                           turler=BASVURU_TURLERI, durumlar=BASVURU_DURUMLARI,
                           sayfa=db.paginate(sorgu, page=sayfa_no(), per_page=SAYFA_BOYU, error_out=False))


@bp.route("/sikayet-talepler/<int:basvuru_id>", methods=["GET", "POST"])
def sikayet_talep_detay(basvuru_id):
    basvuru = bul_404(SikayetTalep, basvuru_id)
    form = BasvuruDurumForm(obj=basvuru)
    if form.validate_on_submit():
        form.populate_obj(basvuru)
        kaydet("Başvuru güncellendi.")
        return redirect(url_for("admin.sikayet_talep_detay", basvuru_id=basvuru_id))
    return render_template("admin/sikayet_talep_detay.html", active_page="sikayet_talep", basvuru=basvuru,
                           form=form), 400 if form.errors else 200


@bp.post("/sikayet-talepler/<int:basvuru_id>/sil")
def sikayet_talep_sil(basvuru_id):
    return sil(bul_404(SikayetTalep, basvuru_id), "Başvuru silindi.", url_for("admin.sikayet_talepler"))


# ---------------------------------------------------------------- Kayıp eşya

@bp.get("/kayip-esya")
def kayip_esya():
    durum = _secili("durum", BASVURU_DURUMLARI)
    sorgu = select(KayipEsya).order_by(KayipEsya.created_at.desc(), KayipEsya.basvuru_id.desc())
    if durum:
        sorgu = sorgu.where(KayipEsya.durum == durum)
    return render_template("admin/kayip_esya.html", active_page="kayip_esya", durum=durum, durumlar=BASVURU_DURUMLARI,
                           sayfa=db.paginate(sorgu, page=sayfa_no(), per_page=SAYFA_BOYU, error_out=False))


@bp.route("/kayip-esya/<int:basvuru_id>", methods=["GET", "POST"])
def kayip_esya_detay(basvuru_id):
    basvuru = bul_404(KayipEsya, basvuru_id)
    form = KayipDurumForm(obj=basvuru)
    if form.validate_on_submit():
        form.populate_obj(basvuru)
        kaydet("Başvuru güncellendi.")
        return redirect(url_for("admin.kayip_esya_detay", basvuru_id=basvuru_id))
    return render_template("admin/kayip_esya_detay.html", active_page="kayip_esya", basvuru=basvuru,
                           form=form), 400 if form.errors else 200


@bp.post("/kayip-esya/<int:basvuru_id>/sil")
def kayip_esya_sil(basvuru_id):
    return sil(bul_404(KayipEsya, basvuru_id), "Başvuru silindi.", url_for("admin.kayip_esya"))
