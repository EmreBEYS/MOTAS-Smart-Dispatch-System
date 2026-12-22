import re

from flask import Blueprint, flash, g, redirect, render_template, request, session, url_for
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from werkzeug.security import check_password_hash, generate_password_hash

from ..extensions import db, limiter
from ..models import Role, User
from ..yetki import guvenli_sonraki, oturum_ac

bp = Blueprint("auth", __name__)

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
MIN_SIFRE_UZUNLUGU = 8
# Kayıtlı olmayan e-postada da aynı süre harcanır; hesap varlığı süreden anlaşılmaz
_SAHTE_HASH = generate_password_hash("sahte-sifre")


@bp.route("/login", methods=["GET", "POST"])
@limiter.limit("5 per minute", methods=["POST"])
def login():
    if request.method == "GET":
        if g.kullanici:
            return redirect(url_for("public.home"))
        return render_template("pages/login.html", form={})

    email = (request.form.get("email") or "").strip().lower()
    sifre = request.form.get("password") or ""
    kullanici = db.session.scalar(select(User).where(func.lower(User.email) == email))
    dogru = check_password_hash(kullanici.password_hash if kullanici else _SAHTE_HASH, sifre)
    if not kullanici or not dogru:
        return render_template("pages/login.html", form=request.form, hata="E-posta veya şifre yanlış."), 401
    oturum_ac(kullanici)
    varsayilan = url_for("admin.dashboard") if kullanici.panel_yetkisi else url_for("public.home")
    return redirect(guvenli_sonraki(request.form.get("sonraki")) or varsayilan)


def _kayit_hatasi(ad, soyad, email, sifre):
    if not ad or not soyad:
        return "Ad ve soyad zorunludur."
    if len(ad) > 100 or len(soyad) > 100:
        return "Ad ve soyad en fazla 100 karakter olabilir."
    if not EMAIL_RE.match(email) or len(email) > 150:
        return "Geçerli bir e-posta adresi girin."
    if len(sifre) < MIN_SIFRE_UZUNLUGU:
        return f"Şifre en az {MIN_SIFRE_UZUNLUGU} karakter olmalıdır."
    return None


@bp.route("/register", methods=["GET", "POST"])
@limiter.limit("5 per minute", methods=["POST"])
def register():
    if request.method == "GET":
        return render_template("pages/register.html", form={}, min_sifre=MIN_SIFRE_UZUNLUGU)

    def hata_ile(mesaj, kod):
        return render_template("pages/register.html", form=request.form, hata=mesaj,
                               min_sifre=MIN_SIFRE_UZUNLUGU), kod

    ad, soyad = ((request.form.get(a) or "").strip() for a in ("name", "surname"))
    email = (request.form.get("email") or "").strip().lower()
    sifre = request.form.get("password") or ""
    if hata := _kayit_hatasi(ad, soyad, email, sifre):
        return hata_ile(hata, 400)
    if db.session.scalar(select(User.user_id).where(func.lower(User.email) == email)):
        return hata_ile("Bu e-posta zaten kayıtlı.", 409)

    kullanici = User(name=ad, surname=soyad, email=email, role_id=Role.KULLANICI)
    kullanici.sifre_belirle(sifre)
    db.session.add(kullanici)
    try:
        db.session.commit()
    except IntegrityError:  # aynı anda ikinci kayıt
        db.session.rollback()
        return hata_ile("Bu e-posta zaten kayıtlı.", 409)
    oturum_ac(kullanici)
    flash("Hesabınız oluşturuldu.", "success")
    return redirect(url_for("public.home"))


@bp.get("/logout")
def logout():
    session.clear()
    return redirect(url_for("public.home"))
