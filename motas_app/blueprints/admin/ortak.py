"""Admin modüllerinin paylaştığı kısa yardımcılar."""
from flask import abort, current_app, flash, redirect, render_template, request
from sqlalchemy.exc import IntegrityError

from ...extensions import db

SAYFA_BOYU = 50


def bul_404(model, kimlik):
    nesne = db.session.get(model, kimlik)
    if nesne is None:
        abort(404)
    return nesne


def sayfa_no():
    return max(1, request.args.get("sayfa", 1, type=int) or 1)


def kaydet(mesaj, cakisma="Bu kayıt zaten var."):
    """Commit eder. Benzersizlik/ilişki çakışmasında geri alıp False döndürür."""
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        current_app.logger.info("Kayıt çakışması", exc_info=True)
        flash(cakisma, "warning")
        return False
    flash(mesaj, "success")
    return True


def form_sayfasi(form, baslik, geri, aktif, sablon="admin/form.html", **baglam):
    """Formu gösterir; doğrulama hatası veya çakışma varsa 400 döner."""
    kod = 400 if request.method == "POST" else 200
    return render_template(sablon, form=form, baslik=baslik, geri=geri, active_page=aktif, **baglam), kod


def sil(nesne, mesaj, hedef, cakisma="Bu kayıt başka kayıtlarda kullanıldığı için silinemedi."):
    db.session.delete(nesne)
    kaydet(mesaj, cakisma)
    return redirect(hedef)
