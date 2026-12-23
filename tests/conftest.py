"""Testler varsayılan olarak bellek içi SQLite'ta çalışır. Aynı testleri
PostgreSQL'de çalıştırmak için adında "test" geçen BOŞ bir veritabanı verin:

    TEST_DATABASE_URL=postgresql://localhost/motas_test pytest
"""
import os
import re
import sys
from datetime import time

# config.py import edilmeden önce ayarlanmalı
TEST_DB = os.environ.get("TEST_DATABASE_URL", "sqlite://")
os.environ["DATABASE_URL"] = TEST_DB
os.environ["SECRET_KEY"] = "test-secret-key"
os.environ["SESSION_COOKIE_SECURE"] = "false"
os.environ["RATELIMIT_ENABLED"] = "true"
os.environ["OPENAI_API_KEY"] = ""

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, KOK)

import pytest
from sqlalchemy import event
from sqlalchemy.engine import Engine
from sqlalchemy.pool import StaticPool
from flask.testing import FlaskClient
from werkzeug.security import generate_password_hash

from motas_app import create_app
from motas_app.extensions import db as _db, limiter
from motas_app.services import rota_agi
from motas_app.models import (Durak, Duyuru, Hat, HatDurak, HatYonu, HatYonuDurak, Otobus, Role, Sefer, Sofor, User)

SQLITE = TEST_DB.startswith("sqlite")
if not SQLITE and "test" not in TEST_DB.rsplit("/", 1)[-1]:
    raise RuntimeError("TEST_DATABASE_URL adında 'test' geçmeli: tablolar her testte silinip yeniden kurulur.")

SIFRE = "dogru-sifre-1"
SIFRE_HASH = generate_password_hash(SIFRE)


@event.listens_for(Engine, "connect")
def _sqlite_fk(baglanti, _kayit):
    if SQLITE:
        baglanti.execute("PRAGMA foreign_keys=ON")


class Istemci(FlaskClient):
    """Her isteği gerçekteki gibi kendi uygulama bağlamında (temiz `g`) çalıştırır
    ve testin oturumunu tazeler; böylece test, isteğin yazdığını görür."""

    def open(self, *args, **kwargs):
        _db.session.rollback()
        with self.application.app_context():
            yanit = super().open(*args, **kwargs)
        _db.session.rollback()
        return yanit


@pytest.fixture(scope="session")
def _app():
    ayarlar = {"TESTING": True}
    if SQLITE:
        ayarlar["SQLALCHEMY_ENGINE_OPTIONS"] = {"poolclass": StaticPool}
    app = create_app(ayarlar)
    app.test_client_class = Istemci
    return app


@pytest.fixture
def app(_app, tmp_path):
    _app.config["DUYURU_KLASORU"] = str(tmp_path)
    limiter.reset()
    rota_agi.sifirla()
    with _app.app_context():
        _db.drop_all()
        _db.create_all()
        _tohum()
        _db.session.remove()
        yield _app
        _db.session.remove()


def _tohum():
    s = _db.session
    s.add_all([Role(role_id=1, role_name="admin"), Role(role_id=2, role_name="user"),
               Role(role_id=3, role_name="operator")])
    s.flush()
    for email, rol in (("admin@motas.test", 1), ("user@motas.test", 2), ("operator@motas.test", 3)):
        u = User(name="Ad", surname="Soyad", email=email, role_id=rol)
        u.password_hash = SIFRE_HASH
        s.add(u)
    duraklar = [Durak(durak_kodu=k, durak_adi=a, latitude=lat, longitude=lon) for k, a, lat, lon in (
        ("10001", "MALİYE DURAĞI", 38.3523, 38.3157), ("10002", "İNÖNÜ CAD. 1", 38.3500, 38.3000),
        ("10003", "MAŞTİ OTOGAR", 38.3400, 38.2500), ("10004", "ÇÖŞNÜK", None, None))]
    s.add_all(duraklar)
    h1 = Hat(hat_kodu="11A", hat_adi="11A - MALİYE - İNÖNÜ CAD. - MAŞTİ")
    h2 = Hat(hat_kodu="2B", hat_adi="2B-Y - ÇÖŞNÜK - MALİYE")
    s.add_all([h1, h2, Hat(hat_kodu="99", hat_adi="99 - PASİF HAT", aktif=False)])
    s.flush()
    m, i, o, c = duraklar
    for tip, sira, cizgi in (("gidis", [m, i, o], [[38.3523, 38.3157], [38.34, 38.25]]), ("donus", [o, i, m], None)):
        y = HatYonu(hat_id=h1.hat_id, yon_tipi=tip, guzergah=cizgi)
        s.add(y)
        s.flush()
        s.add_all(HatYonuDurak(yon_id=y.yon_id, durak_id=d.durak_id, durak_sirasi=n) for n, d in enumerate(sira, 1))
    # 2B: yalnızca eski listede (yön verisi yok)
    s.add_all([HatDurak(hat_id=h2.hat_id, durak_id=c.durak_id, durak_sirasi=1),
               HatDurak(hat_id=h2.hat_id, durak_id=m.durak_id, durak_sirasi=2)])
    s.add_all(Sefer(hat_id=h1.hat_id, gun_tipi=g, yon=y, saat=time(saat))
              for g in ("Hafta İçi", "Hafta Sonu") for y in ("Gidiş", "Dönüş") for saat in (7, 12, 18))
    sofor = Sofor(ad="Ali", soyad="Veli", telefon="05321234567", hat_id=h1.hat_id)
    s.add_all([sofor, Duyuru(baslik="Yayındaki", aciklama="Metin"),
               Duyuru(baslik="Taslak", aciklama="Gizli", yayin_durumu=False)])
    s.flush()
    s.add(Otobus(plaka="44B0001", marka="BMC", model="Procity", kapasite=100, yolcu_sayisi=42, sofor_id=sofor.sofor_id))
    s.commit()


@pytest.fixture
def db(app):
    return _db


@pytest.fixture
def client(app):
    return app.test_client()


def csrf_token(client, yol="/login"):
    html = client.get(yol).get_data(as_text=True)
    m = re.search(r'name="csrf_token" value="([^"]+)"', html)
    assert m, f"{yol} sayfasında csrf_token yok"
    return m.group(1)


def gonder(client, yol, veri=None, token_yolu="/bize-ulasin", **kw):
    """Geçerli CSRF token'ı ile POST."""
    return client.post(yol, data={**(veri or {}), "csrf_token": csrf_token(client, token_yolu)}, **kw)


def giris(client, email="admin@motas.test", sifre=SIFRE, **ek):
    return gonder(client, "/login", {"email": email, "password": sifre, **ek})


@pytest.fixture
def admin(client):
    assert giris(client).status_code == 302
    return client


@pytest.fixture
def operator(app):
    c = app.test_client()
    assert giris(c, "operator@motas.test").status_code == 302
    return c


def bul(model, **kosul):
    return _db.session.query(model).filter_by(**kosul).one_or_none()
