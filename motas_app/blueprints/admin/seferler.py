from flask import flash, redirect, render_template, url_for
from sqlalchemy import case, func, select

from ...extensions import db
from ...forms import SeferForm
from ...models import Hat, Sefer
from ...services import ulasim
from . import bp
from .ortak import bul_404, kaydet, sil

AKTIF = "seferler"


@bp.get("/seferler")
def seferler():
    def say(kosul):
        return func.sum(case((kosul, 1), else_=0))

    sayilar = {r.hat_id: r for r in db.session.execute(
        select(Sefer.hat_id, func.count().label("toplam"),
               say(Sefer.gun_tipi == "Hafta İçi").label("hafta_ici"),
               say(Sefer.gun_tipi.in_(["Hafta Sonu", "Cumartesi", "Pazar"])).label("hafta_sonu"),
               say(Sefer.gun_tipi == "Resmi Tatil").label("tatil")).group_by(Sefer.hat_id))}
    return render_template("admin/seferler.html", active_page=AKTIF, hatlar=ulasim.aktif_hatlar(), sayilar=sayilar)


@bp.route("/seferler/hat/<int:hat_id>", methods=["GET", "POST"])
def sefer_hat_detay(hat_id):
    hat = bul_404(Hat, hat_id)
    form = SeferForm()
    if form.validate_on_submit():
        sefer = Sefer(hat=hat)
        form.populate_obj(sefer)
        db.session.add(sefer)
        kaydet("Sefer eklendi.", "Bu sefer zaten kayıtlı.")
        return redirect(url_for("admin.sefer_hat_detay", hat_id=hat_id))
    for hatalar in form.errors.values():
        flash(hatalar[0], "warning")
    return render_template("admin/sefer_hat_detay.html", active_page=AKTIF, hat=hat, form=form,
                           seferler=ulasim.sefer_tablosu(hat_id)), 400 if form.errors else 200


@bp.post("/seferler/<int:sefer_id>/sil")
def sefer_sil(sefer_id):
    sefer = bul_404(Sefer, sefer_id)
    return sil(sefer, "Sefer silindi.", url_for("admin.sefer_hat_detay", hat_id=sefer.hat_id))
