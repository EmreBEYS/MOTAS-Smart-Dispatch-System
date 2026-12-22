"""Oturum ve rol denetimi. Rol her istekte veritabanından okunur; böylece yetkisi
alınan bir kullanıcı eski çereziyle panele girmeye devam edemez."""
from functools import wraps
from urllib.parse import urlsplit

from flask import abort, g, redirect, request, session, url_for

from .extensions import db
from .models import User


def oturum_ac(kullanici):
    session.clear()
    session["user_id"] = kullanici.user_id


def guvenli_sonraki(hedef):
    """Yalnızca site içi yollara yönlendirir (açık yönlendirme önlemi)."""
    if not hedef or not hedef.startswith("/") or hedef.startswith(("//", "/\\")):
        return None
    if any(ord(c) < 32 for c in hedef) or urlsplit(hedef).netloc:
        return None
    return hedef


def _gerekli(kosul):
    def sarmala(f):
        @wraps(f)
        def ic(*args, **kwargs):
            if g.kullanici is None:
                sonraki = request.full_path.rstrip("?") if request.method == "GET" else None
                return redirect(url_for("auth.login", sonraki=sonraki))
            if not kosul(g.kullanici):
                abort(403)
            return f(*args, **kwargs)
        return ic
    return sarmala


panel_gerekli = _gerekli(lambda k: k.panel_yetkisi)
admin_gerekli = _gerekli(lambda k: k.admin_mi)


def kur(app):
    @app.before_request
    def kullaniciyi_yukle():
        g.kullanici = None
        if request.endpoint == "static":
            return
        user_id = session.get("user_id")
        if user_id is not None:
            g.kullanici = db.session.get(User, user_id)
            if g.kullanici is None:
                session.clear()

    @app.context_processor
    def sablon_degiskenleri():
        return {"kullanici": g.get("kullanici")}
