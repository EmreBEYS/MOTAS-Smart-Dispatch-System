from flask import redirect, render_template, url_for
from sqlalchemy import select
from wtforms.fields.choices import SelectChoice

from ...extensions import db
from ...forms import SoforForm
from ...models import Sofor
from ...services.ulasim import aktif_hatlar
from . import bp
from .ortak import bul_404, form_sayfasi, kaydet, sil

AKTIF = "sofor_yonetimi"


def _form(obj=None):
    form = SoforForm(obj=obj)
    hatlar = aktif_hatlar()
    if obj is not None and obj.hat is not None and not obj.hat.aktif:
        hatlar.append(obj.hat)  # pasife alınmış hatta atanmış şoförün kaydı bozulmasın
    form.hat_id.choices = [SelectChoice("", "Hat atanmadı"), *(SelectChoice(h.hat_id, h.hat_adi) for h in hatlar)]
    return form


@bp.get("/soforler")
def soforler():
    liste = db.session.scalars(select(Sofor).order_by(Sofor.ad, Sofor.soyad)).all()
    return render_template("admin/soforler.html", active_page=AKTIF, soforler=liste)


@bp.route("/sofor-ekle", methods=["GET", "POST"])
def sofor_ekle():
    form = _form()
    if form.validate_on_submit():
        sofor = Sofor()
        form.populate_obj(sofor)
        db.session.add(sofor)
        if kaydet("Şoför eklendi."):
            return redirect(url_for("admin.soforler"))
    return form_sayfasi(form, "Yeni şoför", url_for("admin.soforler"), AKTIF)


@bp.get("/sofor/<int:sofor_id>")
def sofor_detay(sofor_id):
    return render_template("admin/sofor-detay.html", active_page=AKTIF, sofor=bul_404(Sofor, sofor_id))


@bp.route("/sofor-duzenle/<int:sofor_id>", methods=["GET", "POST"])
def sofor_duzenle(sofor_id):
    sofor = bul_404(Sofor, sofor_id)
    form = _form(sofor)
    if form.validate_on_submit():
        form.populate_obj(sofor)
        if kaydet("Şoför güncellendi."):
            return redirect(url_for("admin.sofor_detay", sofor_id=sofor_id))
    return form_sayfasi(form, "Şoförü düzenle", url_for("admin.sofor_detay", sofor_id=sofor_id), AKTIF)


@bp.post("/sofor-sil/<int:sofor_id>")
def sofor_sil(sofor_id):
    return sil(bul_404(Sofor, sofor_id), "Şoför silindi.", url_for("admin.soforler"),
               "Bu şoför bir araca atanmış; önce aracın şoförünü değiştirin.")
