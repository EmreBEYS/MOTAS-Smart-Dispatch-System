"""Admin paneli: CRUD, dosya yükleme, dışa aktarma ve denetim kaydı."""
import io
import re

import pytest
from openpyxl import load_workbook

from motas_app.models import (DenetimKaydi, Durak, Duyuru, Hat, HatYonu, KayipEsya, Otobus, Sefer, SikayetTalep,
                              Sofor)
from motas_app.services.export import _hucre
from tests.conftest import bul, gonder


def test_tum_admin_sayfalari_acilir(admin, app, db):
    db.session.add_all([SikayetTalep(ad_soyad="A", basvuru_turu="Talep", konu="K", mesaj="M"),
                        KayipEsya(ad_soyad="A", telefon="0", esya_turu="E", aciklama="A")])
    db.session.commit()
    denenen = 0
    for r in app.url_map.iter_rules():
        if r.endpoint.startswith("admin.") and "GET" in r.methods:
            y = admin.get(re.sub(r"<[^>]+>", "1", r.rule))
            assert y.status_code in (200, 302), r.rule
            denenen += 1
    assert denenen > 25


def test_silme_get_ile_yapilamaz(admin, app):
    yollar = [r.rule for r in app.url_map.iter_rules() if r.endpoint.endswith("_sil")]
    assert len(yollar) >= 8
    for yol in yollar:
        assert admin.get(re.sub(r"<[^>]+>", "1", yol)).status_code == 405, yol


def test_silme_csrf_ister(admin, db):
    hat_id = bul(Hat, hat_kodu="11A").hat_id
    assert admin.post(f"/admin/hat-sil/{hat_id}").status_code == 400
    assert db.session.get(Hat, hat_id)


# ---------------- hat / durak / sefer

def test_hat_ekle_duzenle_sil(admin, db):
    assert gonder(admin, "/admin/hat-ekle", {"hat_kodu": "5A", "hat_adi": "5A - X", "aktif": "y"}).status_code == 302
    hat_id = bul(Hat, hat_kodu="5A").hat_id
    gonder(admin, f"/admin/hat-duzenle/{hat_id}", {"hat_kodu": "5A", "hat_adi": "5A - Y"})
    h = bul(Hat, hat_kodu="5A")
    assert h.hat_adi == "5A - Y" and h.aktif is False
    gonder(admin, f"/admin/hat-sil/{hat_id}")
    assert bul(Hat, hat_kodu="5A") is None


def test_ayni_hat_kodu_reddedilir(admin):
    r = gonder(admin, "/admin/hat-ekle", {"hat_kodu": "11A", "hat_adi": "kopya"})
    assert r.status_code == 400 and "zaten kayıtlı" in r.text and "kopya" in r.text


def test_hat_silinince_bagli_kayitlar_da_silinir(admin, db):
    hat_id = bul(Hat, hat_kodu="11A").hat_id
    gonder(admin, f"/admin/hat-sil/{hat_id}")
    assert db.session.query(Sefer).count() == 0 and db.session.query(HatYonu).count() == 0
    assert db.session.query(Sofor).one().hat_id is None  # şoför kalır


def test_durak_ekle_dogrular(admin):
    veri = {"durak_kodu": "99999", "durak_adi": "Deneme", "latitude": "41,0", "longitude": "29,0", "aktif": "y"}
    r = gonder(admin, "/admin/durak-ekle", veri)
    assert r.status_code == 400 and "Malatya sınırları dışında" in r.text
    veri.update(latitude="38,35", longitude="38,31")
    assert gonder(admin, "/admin/durak-ekle", veri).status_code == 302
    assert bul(Durak, durak_kodu="99999").konum == (38.35, 38.31)


def test_sefer_ekle_ve_tekrar(admin, db):
    hat_id = bul(Hat, hat_kodu="11A").hat_id
    yol, veri = f"/admin/seferler/hat/{hat_id}", {"gun_tipi": "Resmi Tatil", "yon": "Gidiş", "saat": "09:15"}
    gonder(admin, yol, veri)
    gonder(admin, yol, veri)
    assert db.session.query(Sefer).filter_by(gun_tipi="Resmi Tatil").count() == 1
    assert gonder(admin, yol, {**veri, "gun_tipi": "Uydurma"}).status_code == 400
    assert gonder(admin, yol, {**veri, "saat": "99:99"}).status_code == 400


# ---------------- araç / şoför

def test_arac_duzenleme_yolcu_verisini_silmez(admin):
    a = bul(Otobus, plaka="44B0001")
    veri = {"plaka": "44B0001", "marka": "BMC", "model": "X", "kapasite": 90, "kilometre": 5, "durum": "Aktif", "yogunluk": "Orta"}
    assert gonder(admin, f"/admin/arac-duzenle/{a.otobus_id}", veri).status_code == 302
    a = bul(Otobus, plaka="44B0001")
    assert a.model == "X" and a.yolcu_sayisi == 42
    assert gonder(admin, f"/admin/arac-duzenle/{a.otobus_id}", {**veri, "kapasite": "-1"}).status_code == 400
    assert gonder(admin, f"/admin/arac-duzenle/{a.otobus_id}", {**veri, "kamera_yolu": "javascript:x"}).status_code == 400


def test_araca_atanmis_sofor_silinemez(admin):
    s = bul(Sofor, ad="Ali")
    r = gonder(admin, f"/admin/sofor-sil/{s.sofor_id}", follow_redirects=True)
    assert "bir araca atanmış" in r.text and bul(Sofor, ad="Ali")


def test_sofor_hat_atamasi_kaldirilabilir(admin):
    s = bul(Sofor, ad="Ali")
    veri = {"ad": "Ali", "soyad": "Veli", "durum": "İzinli", "hat_id": ""}
    assert gonder(admin, f"/admin/sofor-duzenle/{s.sofor_id}", veri).status_code == 302
    assert bul(Sofor, ad="Ali").hat_id is None


# ---------------- başvurular

def test_basvuru_durumu(admin, db):
    b, k = SikayetTalep(ad_soyad="A", basvuru_turu="Talep", konu="K", mesaj="M"), \
        KayipEsya(ad_soyad="A", telefon="0", esya_turu="E", aciklama="A")
    db.session.add_all([b, k])
    db.session.commit()
    gonder(admin, f"/admin/sikayet-talepler/{b.id}", {"durum": "Çözüldü", "admin_notu": "tamam"})
    gonder(admin, f"/admin/kayip-esya/{k.basvuru_id}", {"durum": "İnceleniyor"})
    db.session.expire_all()
    assert (b.durum, b.admin_notu, k.durum) == ("Çözüldü", "tamam", "İnceleniyor")
    assert gonder(admin, f"/admin/kayip-esya/{k.basvuru_id}", {"durum": "Uydurma"}).status_code == 400


# ---------------- dosya yükleme

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32
MP4 = b"\x00\x00\x00\x18ftypmp42" + b"\x00" * 16


def _duyuru(client, **dosya):
    return gonder(client, "/admin/duyuru-ekle", {"baslik": "T", "aciklama": "A", "yayin_durumu": "y", **dosya},
                  content_type="multipart/form-data")


def test_gecerli_gorsel_rastgele_adla_kaydedilir(admin, tmp_path):
    assert _duyuru(admin, gorsel=(io.BytesIO(PNG), "benim foto.png", "image/png")).status_code == 302
    ad, = (p.name for p in tmp_path.iterdir())
    assert re.fullmatch(r"[0-9a-f]{32}\.png", ad) and bul(Duyuru, baslik="T").gorsel_yolu.endswith(ad)


@pytest.mark.parametrize("alan, icerik, ad, mime", [
    ("gorsel", b"<?php evil();", "x.php", "image/png"), ("gorsel", b"<html>script</html>", "x.png", "image/png"),
    ("gorsel", PNG, "x.png", "text/html"), ("gorsel", b"<svg onload=x>", "x.svg", "image/svg+xml"),
    ("video", b"x" * 40, "v.mp4", "video/mp4")])
def test_gecersiz_dosya_reddedilir(admin, tmp_path, alan, icerik, ad, mime):
    assert _duyuru(admin, **{alan: (io.BytesIO(icerik), ad, mime)}).status_code == 400
    assert not list(tmp_path.iterdir()) and bul(Duyuru, baslik="T") is None


def test_video_yuklenir_ve_duzenlemede_korunur(admin):
    assert _duyuru(admin, video=(io.BytesIO(MP4), "v.mp4", "video/mp4")).status_code == 302
    d = bul(Duyuru, baslik="T")
    video = d.video_yolu
    assert gonder(admin, f"/admin/duyuru-duzenle/{d.duyuru_id}", {"baslik": "T2", "aciklama": "B"}).status_code == 302
    d = bul(Duyuru, baslik="T2")
    assert d.video_yolu == video and d.yayin_durumu is False


# ---------------- dışa / içe aktarma

def test_excel(admin):
    r = admin.get("/admin/duraklar/excel")
    satirlar = list(load_workbook(io.BytesIO(r.data)).active.values)
    assert satirlar[0][1] == "durak_kodu" and len(satirlar) == 5
    assert _hucre("=HYPERLINK(1)") == "'=HYPERLINK(1)" and _hucre(-5) == -5


def test_konum_ice_aktar(admin, db):
    csv = "durak_kodu;enlem;boylam\n10004;38,36;38,32\n10001;38,36;38,32\n77777;38,3;38,3\n10002;1;2\n"
    r = gonder(admin, "/admin/konum-ice-aktar", {"dosya": (io.BytesIO(csv.encode()), "k.csv")}, follow_redirects=True)
    assert "1 durağın konumu kaydedildi. 1 bilinmeyen durak kodu, 1 hatalı satır" in r.text
    assert bul(Durak, durak_kodu="10004").konum == (38.36, 38.32)
    assert bul(Durak, durak_kodu="10001").konum == (38.3523, 38.3157)  # dolu olana dokunulmaz
    assert db.session.query(DenetimKaydi).one().islem == "toplu"


# ---------------- denetim kaydı

def test_denetim_kaydi_islemleri_yazar(admin, db):
    hat_id = bul(Hat, hat_kodu="11A").hat_id
    gonder(admin, f"/admin/hat-duzenle/{hat_id}", {"hat_kodu": "11A", "hat_adi": "Yeni ad", "aktif": "y"})
    k = db.session.query(DenetimKaydi).one()
    assert (k.islem, k.varlik, k.varlik_id, k.user_email) == ("guncelleme", "hatlar", hat_id, "admin@motas.test")
    assert k.degisiklik == {"hat_adi": ["11A - MALİYE - İNÖNÜ CAD. - MAŞTİ", "Yeni ad"]}
    assert "Yeni ad" in admin.get("/admin/denetim").text


def test_denetim_kisisel_veriyi_yazmaz(admin, db):
    gonder(admin, "/admin/sofor-ekle", {"ad": "Can", "soyad": "Er", "telefon": "05551112233", "durum": "Aktif", "hat_id": ""})
    k = db.session.query(DenetimKaydi).filter_by(varlik="soforler").one()
    assert k.degisiklik["telefon"] == "(gizli)" and "5551112233" not in str(k.degisiklik)


def test_geri_alinan_islem_denetime_dusmez(admin, db):
    gonder(admin, "/admin/hat-ekle", {"hat_kodu": "11A", "hat_adi": "kopya"})
    assert db.session.query(DenetimKaydi).count() == 0


def test_halka_acik_basvuru_denetime_dusmez(admin, db):
    gonder(admin, "/bize-ulasin", {"ad_soyad": "A", "basvuru_turu": "Talep", "konu": "K", "mesaj": "M"})
    assert db.session.query(DenetimKaydi).count() == 0
