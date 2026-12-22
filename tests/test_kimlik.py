"""Giriş, kayıt, oturum, rol, CSRF ve istek sınırı."""
import pytest
from werkzeug.security import check_password_hash

from motas_app.models import Role, User
from motas_app.yetki import guvenli_sonraki
from tests.conftest import SIFRE, bul, csrf_token, giris, gonder


def test_giris_dogru_sifre(client, app):
    r = giris(client, "USER@motas.test")
    assert r.status_code == 302 and r.location == "/"
    cerez = r.headers["Set-Cookie"]
    assert "HttpOnly" in cerez and "SameSite=Lax" in cerez


@pytest.mark.parametrize("email, sifre", [("user@motas.test", "yanlis"), ("yok@motas.test", SIFRE)])
def test_giris_hatasi_ayni_mesaj(client, email, sifre):
    r = giris(client, email, sifre)
    assert r.status_code == 401 and "E-posta veya şifre yanlış" in r.text
    with client.session_transaction() as s:
        assert "user_id" not in s


def test_hash_sifre_olarak_calismaz(client, app):
    assert giris(client, "user@motas.test", bul(User, email="user@motas.test").password_hash).status_code == 401


def test_kayit_hashleyerek_saklar_ve_normal_kullanici_yapar(client):
    r = gonder(client, "/register", {"name": "Ali", "surname": "Veli", "email": "Yeni@Motas.test",
                                     "password": "supersecret1", "role_id": "1"})
    assert r.status_code == 302
    u = bul(User, email="yeni@motas.test")
    assert check_password_hash(u.password_hash, "supersecret1") and u.role_id == Role.KULLANICI


@pytest.mark.parametrize("veri, kod", [
    ({"name": "A", "surname": "B", "email": "gecersiz", "password": "supersecret1"}, 400),
    ({"name": "A", "surname": "B", "email": "a@b.co", "password": "kisa"}, 400),
    ({"name": "", "surname": "B", "email": "a@b.co", "password": "supersecret1"}, 400),
    ({"name": "A", "surname": "B", "email": "USER@motas.test", "password": "supersecret1"}, 409)])
def test_kayit_gecersiz(client, veri, kod):
    r = gonder(client, "/register", veri)
    assert r.status_code == kod and veri["password"] not in r.text


@pytest.mark.parametrize("hedef, sonuc", [
    ("/admin/hatlar?x=1", "/admin/hatlar?x=1"), ("https://kotu.example", None), ("//kotu.example", None),
    ("/\\kotu.example", None), ("javascript:alert(1)", None), ("/\t/kotu.example", None), ("", None), (None, None)])
def test_acik_yonlendirme_engeli(hedef, sonuc):
    assert guvenli_sonraki(hedef) == sonuc


def test_giristen_sonra_istenen_sayfaya_doner(client):
    r = client.get("/admin/hatlar")
    assert r.status_code == 302 and "sonraki=/admin/hatlar" in r.location
    assert giris(client, sonraki="/admin/hatlar").location == "/admin/hatlar"


# ---------------- roller

def test_normal_kullanici_panele_giremez(client):
    giris(client, "user@motas.test")
    assert client.get("/admin/dashboard").status_code == 403
    assert gonder(client, "/admin/hat-sil/1").status_code == 403


def test_operator_yetkileri(operator):
    assert operator.get("/admin/hatlar").status_code == 200
    assert operator.get("/admin/kullanicilar").status_code == 403
    assert operator.get("/admin/denetim").status_code == 403
    u = bul(User, email="operator@motas.test")
    assert gonder(operator, f"/admin/kullanicilar/{u.user_id}/rol", {"role_id": 1}).status_code == 403


def test_rol_degisikligi_acik_oturuma_hemen_yansir(admin, operator, db):
    u = bul(User, email="operator@motas.test")
    assert gonder(admin, f"/admin/kullanicilar/{u.user_id}/rol", {"role_id": 2}).status_code == 302
    assert operator.get("/admin/hatlar").status_code == 403


def test_yonetici_kendi_rolunu_dusuremez(admin):
    u = bul(User, email="admin@motas.test")
    gonder(admin, f"/admin/kullanicilar/{u.user_id}/rol", {"role_id": 2})
    assert bul(User, email="admin@motas.test").role_id == Role.ADMIN


def test_silinen_kullanicinin_oturumu_duser(operator, db):
    db.session.delete(bul(User, email="operator@motas.test"))
    db.session.commit()
    assert operator.get("/admin/hatlar").status_code == 302


# ---------------- CSRF ve sınırlar

def test_csrf_tokensiz_post_reddedilir(client):
    r = client.post("/login", data={"email": "user@motas.test", "password": SIFRE})
    assert r.status_code == 400 and "Oturum doğrulanamadı" in r.text


def test_giris_istek_siniri(client):
    kodlar = [giris(client, "user@motas.test", "yanlis").status_code for _ in range(7)]
    assert kodlar[0] == 401 and kodlar[-1] == 429


def test_ai_istek_siniri(client):
    token = csrf_token(client)
    kodlar = [client.post("/ai-yol-tarifi", data={"csrf_token": token}).status_code for _ in range(12)]
    assert kodlar[0] == 302 and kodlar[-1] == 429
