from flask import redirect, render_template, url_for
from sqlalchemy import func, select

from ...extensions import db
from ...forms import HatForm
from ...metin import hat_sira_anahtari
from ...models import Hat, Sefer
from ...services import ulasim
from . import bp
from .ortak import bul_404, form_sayfasi, kaydet, sil

AKTIF = "hat_yonetimi"
CAKISMA = "Bu hat kodu zaten kayıtlı."


@bp.get("/hatlar")
def hatlar():
    liste = sorted(db.session.scalars(select(Hat)), key=lambda h: hat_sira_anahtari(h.hat_kodu))
    seferler = dict(db.session.execute(select(Sefer.hat_id, func.count()).group_by(Sefer.hat_id)).all())
    return render_template("admin/hatlar.html", active_page=AKTIF, hatlar=liste, seferler=seferler,
                           duraklar=ulasim.hat_durak_sayilari())


@bp.route("/hat-ekle", methods=["GET", "POST"])
def hat_ekle():
    form = HatForm()
    if form.validate_on_submit():
        hat = Hat()
        form.populate_obj(hat)
        db.session.add(hat)
        if kaydet("Hat eklendi.", CAKISMA):
            return redirect(url_for("admin.hat_detay", hat_id=hat.hat_id))
    return form_sayfasi(form, "Yeni hat", url_for("admin.hatlar"), AKTIF)


@bp.get("/hat/<int:hat_id>")
def hat_detay(hat_id):
    hat = bul_404(Hat, hat_id)
    yonler = ulasim.hat_yonleri(hat_id)
    return render_template("admin/hat-detay.html", active_page=AKTIF, hat=hat, yonler=yonler,
                           harita_verisi=[ulasim.harita_yonu(y) for y in yonler],
                           seferler=ulasim.sefer_tablosu(hat_id))


@bp.route("/hat-duzenle/<int:hat_id>", methods=["GET", "POST"])
def hat_duzenle(hat_id):
    hat = bul_404(Hat, hat_id)
    form = HatForm(obj=hat)
    if form.validate_on_submit():
        form.populate_obj(hat)
        if kaydet("Hat güncellendi.", CAKISMA):
            return redirect(url_for("admin.hat_detay", hat_id=hat_id))
    return form_sayfasi(form, "Hattı düzenle", url_for("admin.hat_detay", hat_id=hat_id), AKTIF)


@bp.post("/hat-sil/<int:hat_id>")
def hat_sil(hat_id):
    return sil(bul_404(Hat, hat_id), "Hat silindi.", url_for("admin.hatlar"))
