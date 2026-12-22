from flask import redirect, render_template, url_for
from sqlalchemy import select

from ...extensions import db
from ...forms import AracForm
from ...models import Otobus
from ...services.export import excel_gonder
from . import bp
from .ortak import bul_404, form_sayfasi, kaydet, sil

AKTIF = "otobus_yonetimi"
CAKISMA = "Bu plaka zaten kayıtlı."


def _tumu():
    return db.session.scalars(select(Otobus).order_by(Otobus.plaka)).all()


@bp.get("/araclar")
def araclar():
    return render_template("admin/araclar.html", active_page=AKTIF, araclar=_tumu())


@bp.get("/araclar/excel")
def araclar_excel():
    alanlar = ["otobus_id", "plaka", "marka", "model", "kapasite", "kilometre", "durum", "yogunluk",
               "yolcu_sayisi", "doluluk_orani", "son_goruntu_zamani"]
    return excel_gonder("otobusler_listesi.xlsx", alanlar, ([getattr(a, x) for x in alanlar] for a in _tumu()))


@bp.route("/arac-ekle", methods=["GET", "POST"])
def arac_ekle():
    form = AracForm()
    if form.validate_on_submit():
        arac = Otobus()
        form.populate_obj(arac)
        db.session.add(arac)
        if kaydet("Araç eklendi.", CAKISMA):
            return redirect(url_for("admin.araclar"))
    return form_sayfasi(form, "Yeni araç", url_for("admin.araclar"), AKTIF)


@bp.get("/arac/<int:otobus_id>")
def arac_detay(otobus_id):
    return render_template("admin/arac-detay.html", active_page=AKTIF, arac=bul_404(Otobus, otobus_id))


@bp.route("/arac-duzenle/<int:otobus_id>", methods=["GET", "POST"])
def arac_duzenle(otobus_id):
    arac = bul_404(Otobus, otobus_id)
    form = AracForm(obj=arac)
    if form.validate_on_submit():
        form.populate_obj(arac)
        if kaydet("Araç güncellendi.", CAKISMA):
            return redirect(url_for("admin.arac_detay", otobus_id=otobus_id))
    return form_sayfasi(form, "Aracı düzenle", url_for("admin.arac_detay", otobus_id=otobus_id), AKTIF)


@bp.post("/arac-sil/<int:otobus_id>")
def arac_sil(otobus_id):
    return sil(bul_404(Otobus, otobus_id), "Araç silindi.", url_for("admin.araclar"))
