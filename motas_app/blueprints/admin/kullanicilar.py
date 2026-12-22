"""Kullanıcı rolleri ve denetim kaydı: yalnızca yöneticiler."""
from flask import abort, flash, g, redirect, render_template, request, url_for
from sqlalchemy import select

from ...extensions import db
from ...models import DenetimKaydi, Role, User
from ...yetki import admin_gerekli
from . import bp
from .ortak import SAYFA_BOYU, bul_404, kaydet, sayfa_no


@bp.get("/kullanicilar")
@admin_gerekli
def kullanicilar():
    return render_template("admin/kullanicilar.html", active_page="kullanicilar",
                           kullanicilar=db.session.scalars(select(User).order_by(User.user_id)).all(),
                           roller=db.session.scalars(select(Role).order_by(Role.role_id)).all())


@bp.post("/kullanicilar/<int:user_id>/rol")
@admin_gerekli
def kullanici_rol(user_id):
    hedef = bul_404(User, user_id)
    rol = db.session.get(Role, request.form.get("role_id", type=int) or 0)
    if rol is None:
        abort(400)
    # Kendi yetkisini düşüremediği için sistemde her zaman en az bir yönetici kalır
    if hedef.user_id == g.kullanici.user_id:
        flash("Kendi rolünüzü değiştiremezsiniz.", "warning")
    elif hedef.role_id != rol.role_id:
        hedef.role_id = rol.role_id
        kaydet(f"{hedef.email} artık: {rol.etiket}")
    return redirect(url_for("admin.kullanicilar"))


@bp.get("/denetim")
@admin_gerekli
def denetim_kayitlari():
    islem, varlik = request.args.get("islem", ""), request.args.get("varlik", "")
    sorgu = select(DenetimKaydi).order_by(DenetimKaydi.kayit_id.desc())
    if islem in DenetimKaydi.ISLEMLER:
        sorgu = sorgu.where(DenetimKaydi.islem == islem)
    if varlik:
        sorgu = sorgu.where(DenetimKaydi.varlik == varlik)
    return render_template(
        "admin/denetim.html", active_page="denetim", islem=islem, varlik=varlik, islemler=DenetimKaydi.ISLEMLER,
        varliklar=db.session.scalars(select(DenetimKaydi.varlik).distinct().order_by(DenetimKaydi.varlik)).all(),
        sayfa=db.paginate(sorgu, page=sayfa_no(), per_page=SAYFA_BOYU, error_out=False))
