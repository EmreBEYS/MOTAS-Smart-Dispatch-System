import io

import pytest

import app as app_module
from konum import KonumHatasi, KoordinatHatasi, konum_tablosu_oku, koordinat_dogrula
from tests.conftest import csrf_token, login_as


# ---------- 3.1 koordinat doğrulama ----------

@pytest.mark.parametrize("enlem, boylam", [
    ("38.3554", "38.3095"), ("38,3554", "38,3095"), (" 38.3554 ", "38.3095"), (38.3554, 38.3095)])
def test_gecerli_koordinat(enlem, boylam):
    assert koordinat_dogrula(enlem, boylam) == (38.3554, 38.3095)


@pytest.mark.parametrize("enlem, boylam", [
    ("", "38.3"), (None, "38.3"), ("abc", "38.3"), ("nan", "38.3"), ("inf", "38.3"),
    ("41.0082", "28.9784"),       # İstanbul
    ("0", "0"), ("38.3.5", "38.3"), ("1e1", "38.3"), ("38.35; DROP", "38.3")])
def test_gecersiz_koordinat(enlem, boylam):
    with pytest.raises(KoordinatHatasi):
        koordinat_dogrula(enlem, boylam)


# ---------- 3.2 toplu içe aktarma ----------

def test_csv_noktali_virgul_ve_ondalik_virgul():
    csv = "Durak Kodu;Enlem;Boylam\n10001;38,3480;38,3180\n10002;99;38,3\n;38,3;38,3\n"
    konumlar, hatalar = konum_tablosu_oku(io.BytesIO(csv.encode("utf-8-sig")), "d.csv")
    assert konumlar == {"10001": (38.348, 38.318)}
    assert len(hatalar) == 2 and "10002" in hatalar[0]


def test_eksik_sutun_ve_yanlis_uzanti():
    with pytest.raises(KonumHatasi):
        konum_tablosu_oku(io.BytesIO(b"kod,enlem\n1,38\n"), "d.csv")
    with pytest.raises(KonumHatasi):
        konum_tablosu_oku(io.BytesIO(b""), "d.exe")


# ---------- 3.5 yakındaki durak ----------

def yakin_iste(client, **govde):
    return client.post("/yakin-duraklar", headers={"X-CSRFToken": csrf_token(client)}, **govde)


def test_yakin_duraklar_sinir_disi_ve_bozuk_istek(client, db):
    r = yakin_iste(client, json={"lat": 41.0, "lon": 29.0})
    assert r.status_code == 400 and "Malatya" in r.get_json()["hata"]
    for govde in ({"json": [1]}, {"data": "x"}):
        r = yakin_iste(client, **govde)
        assert r.status_code == 400 and r.get_json()["hata"] == "Geçersiz istek."
    assert not any("mesafe" in q for q, _ in db.queries)


def test_yakin_duraklar_gecerli(client):
    r = yakin_iste(client, json={"lat": 38.35, "lon": 38.31})
    assert r.status_code == 200 and r.get_json() == []


def test_yakin_duraklar_get_ve_csrfsiz_reddedilir(csrf_client):
    assert csrf_client.get("/yakin-duraklar").status_code == 405
    assert csrf_client.post("/yakin-duraklar", json={"lat": 38.35, "lon": 38.31}).status_code == 400


# ---------- 3.4 / 3.6 harita ve admin ----------

def test_harita_sayfasi(client):
    html = client.get("/harita").get_data(as_text=True)
    assert "leaflet.js" in html and "durakHaritasi" in html


def test_harita_yonu_cizgi_yoksa_yaklasik():
    yon = {"baslik": "Gidiş", "guzergah": None, "duraklar": [
        {"durak_id": 1, "durak_adi": "A", "durak_sirasi": 1, "latitude": 38.3, "longitude": 38.2},
        {"durak_id": 2, "durak_adi": "B", "durak_sirasi": 2, "latitude": None, "longitude": None}]}
    v = app_module.harita_yonu(yon)
    assert v["yaklasik"] and v["cizgi"] == [[38.3, 38.2]] and len(v["duraklar"]) == 1


def test_admin_durak_ekle_dogrular(client, db):
    login_as(client, "admin@motas.test", "adminpass123")
    form = {"csrf_token": csrf_token(client, "/admin/durak-ekle"), "durak_kodu": "99999",
            "durak_adi": "Deneme", "latitude": "41,0", "longitude": "29,0", "aktif": "true"}
    r = client.post("/admin/durak-ekle", data=form)
    assert r.status_code == 400 and "Malatya" in r.get_data(as_text=True)
    assert not any(q.startswith("insert into duraklar") for q, _ in db.queries)
    form.update(latitude="38,35", longitude="38,31")
    assert client.post("/admin/durak-ekle", data=form).status_code == 302
    params = next(p for q, p in db.queries if q.startswith("insert into duraklar"))
    assert params == ("99999", "Deneme", 38.35, 38.31, True)


def test_konum_raporu_ve_yukleme_yalnizca_admin(client):
    assert client.get("/admin/konum-raporu").status_code == 302
    login_as(client, "user@motas.test", "userpass123")
    assert client.get("/admin/konum-raporu").location == "/"
    assert client.post("/admin/konum-ice-aktar",
                       data={"csrf_token": csrf_token(client, "/bize-ulasin")}).location == "/"
