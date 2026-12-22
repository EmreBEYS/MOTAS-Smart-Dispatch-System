import io
import os
import re
import subprocess
import sys

import pytest
from werkzeug.security import check_password_hash

import app as app_module
from tests.conftest import csrf_token, login_as

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


# ---------------- 1.1 şifre hash ----------------

def test_login_dogru_sifre_ve_hash(csrf_client, db):
    r = login_as(csrf_client, "user@motas.test", "userpass123")
    assert r.status_code == 302
    with csrf_client.session_transaction() as s:
        assert s["user"] == "user@motas.test"


def test_login_yanlis_sifre(csrf_client, db):
    r = login_as(csrf_client, "user@motas.test", "yanlis")
    assert r.status_code == 401
    with csrf_client.session_transaction() as s:
        assert "user" not in s


def test_login_duz_metin_hash_ile_giris_yapilamaz(csrf_client, db):
    h = db.users["user@motas.test"]["hash"]
    r = login_as(csrf_client, "user@motas.test", h)  # hash'in kendisi şifre olarak çalışmamalı
    assert r.status_code == 401


def test_register_sifreyi_hashleyerek_saklar(csrf_client, db):
    token = csrf_token(csrf_client, "/register")
    r = csrf_client.post("/register", data={
        "name": "Ali", "surname": "Veli", "email": "Yeni@Motas.test",
        "password": "supersecret1", "csrf_token": token})
    assert r.status_code == 302
    kayit = db.users["yeni@motas.test"]
    assert kayit["hash"] != "supersecret1"
    assert check_password_hash(kayit["hash"], "supersecret1")
    assert kayit["role"] == 2


@pytest.mark.parametrize("veri", [
    {"name": "A", "surname": "B", "email": "gecersiz", "password": "supersecret1"},
    {"name": "A", "surname": "B", "email": "a@b.co", "password": "kisa"},
    {"name": "", "surname": "B", "email": "a@b.co", "password": "supersecret1"},
])
def test_register_gecersiz_girdi(csrf_client, db, veri):
    veri["csrf_token"] = csrf_token(csrf_client, "/register")
    assert csrf_client.post("/register", data=veri).status_code == 400


def test_register_mevcut_email(csrf_client, db):
    token = csrf_token(csrf_client, "/register")
    r = csrf_client.post("/register", data={"name": "A", "surname": "B", "email": "user@motas.test",
                                            "password": "supersecret1", "csrf_token": token})
    assert r.status_code == 409


def test_migrasyon_betigi_derlenir():
    r = subprocess.run([sys.executable, "-m", "py_compile",
                        os.path.join(KOK, "database", "migrate_password_hash.py")],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr


# ---------------- 1.2 SECRET_KEY / debug ----------------

def _config_calistir(kod, secret=None, extra=None):
    """config.py'yi ai.env'den bağımsız, geçici dizinde çalıştırır."""
    import tempfile, shutil
    env = {k: v for k, v in os.environ.items()
           if k not in ("SECRET_KEY", "SESSION_COOKIE_SECURE")}
    if secret:
        env["SECRET_KEY"] = secret
    env["PYTHONIOENCODING"] = "utf-8"
    env.update(extra or {})
    with tempfile.TemporaryDirectory() as d:
        shutil.copy(os.path.join(KOK, "config.py"), d)
        return subprocess.run(
            [sys.executable, "-c", f"import sys; sys.path.insert(0, r'{d}'); {kod}"],
            env=env, capture_output=True, text=True, encoding="utf-8", errors="replace")


def test_secret_key_zorunlu():
    r = _config_calistir("import config")
    assert r.returncode != 0
    assert "SECRET_KEY" in r.stderr


def test_secret_key_bos_olamaz():
    assert _config_calistir("import config", secret="   ").returncode != 0


def test_varsayilan_secret_yok():
    assert app_module.app.secret_key != "dev-secret-key"


def test_debug_kapali():
    kaynak = open(os.path.join(KOK, "app.py"), encoding="utf-8").read()
    assert "debug=True" not in kaynak


# ---------------- 1.4 CSRF ----------------

def test_csrf_tokensiz_post_reddedilir(csrf_client, db):
    r = csrf_client.post("/login", data={"email": "user@motas.test", "password": "userpass123"})
    assert r.status_code == 400


def test_silme_get_ile_yapilamaz(csrf_client, db):
    login_as(csrf_client, "admin@motas.test", "adminpass123")
    for yol in ["/admin/hat-sil/1", "/admin/durak-sil/1", "/admin/arac-sil/1",
                "/admin/duyuru-sil/1", "/admin/sofor-sil/1"]:
        assert csrf_client.get(yol).status_code == 405, yol
    assert db.deleted == []


def test_silme_csrf_tokensiz_reddedilir(csrf_client, db):
    login_as(csrf_client, "admin@motas.test", "adminpass123")
    r = csrf_client.post("/admin/hat-sil/1")
    assert r.status_code == 400
    assert db.deleted == []


def test_silme_tokenli_calisir(csrf_client, db):
    login_as(csrf_client, "admin@motas.test", "adminpass123")
    token = csrf_token(csrf_client, "/login")
    r = csrf_client.post("/admin/duyuru-sil/1", data={"csrf_token": token})
    assert r.status_code == 302
    assert any(q.startswith("delete from duyurular") for q in db.deleted)


def test_tum_post_formlarinda_csrf_token_var():
    sablon_kok = os.path.join(KOK, "templates")
    form_re = re.compile(r'<form\b[^>]*\bmethod="POST"[^>]*>(.{0,200})', re.I | re.S)
    eksik = []
    for dizin, _, dosyalar in os.walk(sablon_kok):
        for f in dosyalar:
            if not f.endswith(".html"):
                continue
            icerik = open(os.path.join(dizin, f), encoding="utf-8").read()
            for m in form_re.finditer(icerik):
                if "csrf_token" not in m.group(0):
                    eksik.append(f)
    assert not eksik, f"CSRF token eksik: {eksik}"


def test_silme_baglantilari_artik_get_degil():
    for dizin, _, dosyalar in os.walk(os.path.join(KOK, "templates")):
        for f in dosyalar:
            if not f.endswith(".html"):
                continue
            icerik = open(os.path.join(dizin, f), encoding="utf-8").read()
            assert not re.search(r'<a [^>]*url_for\(\'admin_\w+_sil\'', icerik), f


# ---------------- 1.5 test-db, hata mesajları ----------------

def test_test_db_rotasi_yok(client):
    assert client.get("/test-db").status_code == 404


def test_hata_mesaji_sizdirmaz(app, client, monkeypatch):
    def patla():
        raise Exception("host=gizli-sunucu password=ÇOKGİZLİ")
    monkeypatch.setattr(app_module, "get_db_connection", patla)
    r = client.get("/duraklar")
    assert r.status_code == 500
    govde = r.get_data(as_text=True)
    assert "ÇOKGİZLİ" not in govde and "gizli-sunucu" not in govde


def test_kodda_ham_hata_donusu_kalmadi():
    kaynak = open(os.path.join(KOK, "app.py"), encoding="utf-8").read()
    assert not re.search(r'return f".*\{e\}', kaynak)
    assert "str(e)" not in kaynak


# ---------------- 1.6 çerez ----------------

def test_cerez_ayarlari(app):
    assert app.config["SESSION_COOKIE_HTTPONLY"] is True
    assert app.config["SESSION_COOKIE_SAMESITE"] == "Lax"


def test_cerez_secure_varsayilan_true():
    r = _config_calistir("import config; print(config.Config.SESSION_COOKIE_SECURE)", secret="x")
    assert r.returncode == 0, r.stderr
    assert r.stdout.strip() == "True"


def test_cerez_secure_env_ile_kapatilabilir():
    r = _config_calistir("import config; print(config.Config.SESSION_COOKIE_SECURE)",
                         secret="x", extra={"SESSION_COOKIE_SECURE": "false"})
    assert r.stdout.strip() == "False"


def test_set_cookie_httponly_samesite(csrf_client, db):
    r = login_as(csrf_client, "user@motas.test", "userpass123")
    cerez = r.headers.get("Set-Cookie", "")
    assert "HttpOnly" in cerez and "SameSite=Lax" in cerez


# ---------------- 1.7 rate limit ----------------

def test_login_rate_limit(csrf_client, db):
    kodlar = [login_as(csrf_client, "user@motas.test", "yanlis").status_code for _ in range(12)]
    assert 429 in kodlar
    assert kodlar[0] == 401


def test_ai_yol_tarifi_rate_limit(csrf_client, db):
    token = csrf_token(csrf_client)
    kodlar = [csrf_client.post("/ai-yol-tarifi", data={"nereden": "", "nereye": "", "csrf_token": token}).status_code
              for _ in range(12)]
    assert 429 in kodlar


# ---------------- 1.8 dosya yükleme ----------------

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32


def _duyuru_post(client, db, gorsel=None, video=None):
    login_as(client, "admin@motas.test", "adminpass123")
    token = csrf_token(client)
    data = {"baslik": "T", "aciklama": "A", "yayin_durumu": "true", "csrf_token": token}
    if gorsel:
        data["gorsel"] = gorsel
    if video:
        data["video"] = video
    return client.post("/admin/duyuru-ekle", data=data, content_type="multipart/form-data")


@pytest.fixture
def upload_dir(tmp_path, monkeypatch):
    monkeypatch.setattr(app_module, "DUYURU_UPLOAD_FOLDER", str(tmp_path))
    return tmp_path


def test_gecerli_gorsel_rastgele_adla_kaydedilir(csrf_client, db, upload_dir):
    r = _duyuru_post(csrf_client, db, gorsel=(io.BytesIO(PNG), "benim foto.png", "image/png"))
    assert r.status_code == 302
    dosyalar = list(upload_dir.iterdir())
    assert len(dosyalar) == 1
    assert re.fullmatch(r"[0-9a-f]{32}\.png", dosyalar[0].name)


def test_php_uzantisi_reddedilir(csrf_client, db, upload_dir):
    r = _duyuru_post(csrf_client, db, gorsel=(io.BytesIO(b"<?php evil();"), "x.php", "image/png"))
    assert r.status_code == 400 and not list(upload_dir.iterdir())


def test_uzanti_png_ama_icerik_degil(csrf_client, db, upload_dir):
    r = _duyuru_post(csrf_client, db, gorsel=(io.BytesIO(b"<html>script</html>"), "x.png", "image/png"))
    assert r.status_code == 400 and not list(upload_dir.iterdir())


def test_yanlis_mime_reddedilir(csrf_client, db, upload_dir):
    r = _duyuru_post(csrf_client, db, gorsel=(io.BytesIO(PNG), "x.png", "text/html"))
    assert r.status_code == 400


def test_video_imza_kontrolu(csrf_client, db, upload_dir):
    mp4 = b"\x00\x00\x00\x18ftypmp42" + b"\x00" * 16
    assert _duyuru_post(csrf_client, db, video=(io.BytesIO(mp4), "v.mp4", "video/mp4")).status_code == 302
    assert _duyuru_post(csrf_client, db, video=(io.BytesIO(b"x" * 40), "v.mp4", "video/mp4")).status_code == 400


def test_boyut_siniri_tanimli(app):
    assert app.config["MAX_CONTENT_LENGTH"] and app.config["MAX_CONTENT_LENGTH"] <= 200 * 1024 * 1024


# ---------------- 1.3 gitignore ----------------

def test_gitignore_sirlari_kapsar():
    icerik = open(os.path.join(KOK, ".gitignore"), encoding="utf-8").read()
    for satir in ("ai.env", ".env", "__pycache__/", "exports/"):
        assert satir in icerik.splitlines(), satir


def test_repoda_ai_env_takip_edilmiyor():
    r = subprocess.run(["git", "ls-files"], cwd=KOK, capture_output=True, text=True)
    takip = r.stdout.splitlines()
    assert "ai.env" not in takip and ".env" not in takip
