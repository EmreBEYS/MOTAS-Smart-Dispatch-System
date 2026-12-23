import logging
import os

from flask import Flask

from .extensions import csrf, db, limiter, migrate

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def create_app(ayarlar=None):
    """Uygulama fabrikası. `ayarlar` sözlüğü Config değerlerini ezer (testler için)."""
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

    app = Flask(__name__,
                template_folder=os.path.join(KOK, "templates"),
                static_folder=os.path.join(KOK, "static"))
    app.config.from_object("config.Config")
    app.config.update(ayarlar or {})
    if not app.config["SQLALCHEMY_DATABASE_URI"]:
        raise RuntimeError("DATABASE_URL tanımlı değil (ai.env veya ortam değişkeni).")

    db.init_app(app)
    migrate.init_app(app, db, directory=os.path.join(KOK, "migrations"))
    csrf.init_app(app)
    limiter.init_app(app)

    from . import cli, filtreler, hatalar, yetki
    from .blueprints import admin, api, auth, public
    from .services import denetim, rota_agi  # noqa: F401  (oturum dinleyicilerini bağlar)

    yetki.kur(app)
    filtreler.kur(app)
    hatalar.kur(app)
    cli.kur(app)

    app.register_blueprint(public.bp)
    app.register_blueprint(auth.bp)
    app.register_blueprint(api.bp, url_prefix="/api")
    app.register_blueprint(admin.bp, url_prefix="/admin")

    @app.after_request
    def guvenlik_basliklari(yanit):
        yanit.headers.setdefault("X-Content-Type-Options", "nosniff")
        yanit.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        # OpenStreetMap karoları Referer ister; adresin yalnızca kökü gönderilir
        yanit.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        return yanit

    return app
