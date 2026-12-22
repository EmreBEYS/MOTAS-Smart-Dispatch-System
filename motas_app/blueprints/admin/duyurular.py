from flask import redirect, render_template, url_for
from sqlalchemy import select

from ...extensions import db
from ...forms import DuyuruForm
from ...models import Duyuru
from ...services.dosya import DosyaHatasi, guvenli_kaydet
from . import bp
from .ortak import bul_404, form_sayfasi, kaydet, sil

AKTIF = "duyurular"


@bp.get("/duyurular")
def duyurular():
    liste = db.session.scalars(select(Duyuru).order_by(Duyuru.created_at.desc(), Duyuru.duyuru_id.desc())).all()
    return render_template("admin/duyurular.html", active_page=AKTIF, duyurular=liste)


def _duyuru_formu(duyuru, baslik):
    form = DuyuruForm(obj=duyuru if duyuru.duyuru_id else None)
    if form.validate_on_submit():
        try:
            for alan, sutun in ((form.gorsel, "gorsel_yolu"), (form.video, "video_yolu")):
                if getattr(alan.data, "filename", ""):
                    try:
                        setattr(duyuru, sutun, guvenli_kaydet(alan.data, alan.name))
                    except DosyaHatasi as e:
                        alan.errors = [e.mesaj]
                        raise
        except DosyaHatasi:
            db.session.rollback()
        else:
            duyuru.baslik, duyuru.aciklama = form.baslik.data, form.aciklama.data
            duyuru.yayin_durumu = form.yayin_durumu.data
            db.session.add(duyuru)
            if kaydet("Duyuru kaydedildi."):
                return redirect(url_for("admin.duyurular"))
    return form_sayfasi(form, baslik, url_for("admin.duyurular"), AKTIF)


@bp.route("/duyuru-ekle", methods=["GET", "POST"])
def duyuru_ekle():
    return _duyuru_formu(Duyuru(), "Yeni duyuru")


@bp.route("/duyuru-duzenle/<int:duyuru_id>", methods=["GET", "POST"])
def duyuru_duzenle(duyuru_id):
    return _duyuru_formu(bul_404(Duyuru, duyuru_id), "Duyuruyu düzenle")


@bp.post("/duyuru-sil/<int:duyuru_id>")
def duyuru_sil(duyuru_id):
    return sil(bul_404(Duyuru, duyuru_id), "Duyuru silindi.", url_for("admin.duyurular"))
