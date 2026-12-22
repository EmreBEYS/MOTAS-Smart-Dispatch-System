"""Yapılandırma, depo ve şablon güvenceleri."""
import os
import re
import shutil
import subprocess
import sys

import pytest

from tests.conftest import KOK


def _oku(*yol):
    with open(os.path.join(KOK, *yol), encoding="utf-8") as f:
        return f.read()


def _sablonlar():
    for dizin, _, dosyalar in os.walk(os.path.join(KOK, "templates")):
        for f in dosyalar:
            if f.endswith(".html"):
                yield os.path.relpath(os.path.join(dizin, f), KOK)


def _config(tmp_path, kod="import config", **ortam):
    """config.py'yi ai.env'den bağımsız, geçici dizinde çalıştırır."""
    shutil.copy(os.path.join(KOK, "config.py"), tmp_path)
    env = {k: v for k, v in os.environ.items() if k not in ("SECRET_KEY", "SESSION_COOKIE_SECURE", "DATABASE_URL")}
    return subprocess.run([sys.executable, "-c", f"import sys; sys.path.insert(0, {str(tmp_path)!r}); {kod}"],
                          env={**env, "PYTHONIOENCODING": "utf-8", **ortam}, capture_output=True, text=True, encoding="utf-8")


@pytest.mark.parametrize("ortam", [{}, {"SECRET_KEY": "   "}, {"SECRET_KEY": "your_secret_key"}])
def test_secret_key_zorunlu_ve_ornek_olamaz(tmp_path, ortam):
    r = _config(tmp_path, **ortam)
    assert r.returncode != 0 and "SECRET_KEY" in r.stderr


def test_config_varsayilanlari(tmp_path):
    r = _config(tmp_path, "from config import Config as C; print(C.SESSION_COOKIE_SECURE, C.SESSION_COOKIE_HTTPONLY, "
                "C.OPENAI_API_KEY, C.SQLALCHEMY_DATABASE_URI, C.MAX_CONTENT_LENGTH <= 200 * 1024 * 1024)",
                SECRET_KEY="x", OPENAI_API_KEY="your_openai_api_key", DATABASE_URL="postgres://u:p@h/d")
    assert r.stdout.split() == ["True", "True", "None", "postgresql+psycopg2://u:p@h/d", "True"], r.stderr


def test_debug_kapali():
    assert "debug=True" not in _oku("app.py")


def test_post_formlarinda_csrf_token_var():
    form_re = re.compile(r'<form\b[^>]*\bmethod="POST".{0,400}', re.I | re.S)
    eksik = [s for s in _sablonlar() for f in form_re.findall(_oku(s)) if "csrf_token()" not in f]
    assert not eksik


def test_url_for_hedefleri_gecerli(app):
    hedefler = {r.endpoint for r in app.url_map.iter_rules()}
    for s in _sablonlar():
        metin = _oku(s)
        for ad in re.findall(r"url_for\(\s*'([\w.]+)'", metin) + re.findall(r"\bbag\('([\w.]+)'", metin):
            assert ad in hedefler, (s, ad)


def test_bos_baglanti_kalmadi():
    assert not [s for s in _sablonlar() if 'href="#"' in _oku(s)]


def test_depoda_sir_yok():
    satirlar = _oku(".gitignore").splitlines()
    for s in ("ai.env", "ai.env.*", ".env", "__pycache__/", "exports/"):
        assert s in satirlar, s
    assert "*.env" in _oku(".dockerignore").splitlines()
    if os.path.isdir(os.path.join(KOK, ".git")):
        takip = subprocess.run(["git", "ls-files"], cwd=KOK, capture_output=True, text=True).stdout.splitlines()
        assert not {"ai.env", ".env", "ai.env.save"} & set(takip)
    assert not re.search(r"sk-[A-Za-z0-9]{10,}", _oku(".env.example"))


def test_requirements_sabit():
    satirlar = [s for s in _oku("requirements.txt").splitlines() if s.strip()]
    assert all("==" in s for s in satirlar)


def test_modeller_ve_migrasyonlar_ayni_tablolari_tanimlar(app, db):
    metin = _oku("migrations", "versions", "0001_temel.py") + _oku("migrations", "versions", "0002_roller_ve_denetim.py")
    for tablo in db.metadata.tables:
        assert f"'{tablo}'" in metin, tablo
