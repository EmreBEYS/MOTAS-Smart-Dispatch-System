"""Halka açık sayfalar, API, rota bulucu ve hata sayfaları."""
import io
import json
from datetime import datetime

import pytest

from motas_app.metin import guzergah_adi, hat_sira_anahtari, sade, tr_baslik
from motas_app.models import Durak, Duyuru, Hat, KayipEsya, SikayetTalep
from motas_app.services import ai_assistant, hava, route_planner, ulasim
from tests.conftest import bul, csrf_token, gonder


# ---------------- metin

def test_turkce_metin():
    assert sade("İNÖNÜ ÜNV. ÇÖŞNÜK") == "inonu unv cosnuk" == sade("inönü ünv, çöşnük")
    assert tr_baslik("ZAFER MAH. IŞIK") == "Zafer Mah. Işık"
    assert tr_baslik("TOKİ M.B.B. İSTASYON") == "TOKİ M.B.B. İstasyon"
    assert guzergah_adi("11B-V - VENK - T.ÖZAL") == "Venk – T.Özal"
    assert sorted(["150", "2A", "10Z", "2İ"], key=hat_sira_anahtari) == ["2A", "2İ", "10Z", "150"]


# ---------------- sayfalar

@pytest.mark.parametrize("yol", ["/", "/hatlar", "/duraklar", "/duraklar?q=inonu", "/harita", "/duyurular", "/ara",
                                 "/ara?q=mal", "/nasil-giderim", "/bize-ulasin", "/kayip-esya-basvurusu",
                                 "/login", "/register", "/saglik"])
def test_sayfalar_acilir(client, yol):
    assert client.get(yol).status_code == 200


def test_resmi_olmadigi_her_sayfada_yazar(client):
    for yol in ("/", "/login", "/yok"):
        assert "resmî MOTAŞ sitesi değildir" in client.get(yol).text


def test_hat_detay(client):
    r = client.get(f"/hat-detay/{bul(Hat, hat_kodu='11A').hat_id}")
    assert r.status_code == 200
    assert "Maliye Durağı" in r.text and "Gidiş durakları" in r.text and "Dönüş durakları" in r.text
    assert "hafta sonu saatleri gösteriliyor" in r.text  # ayrı tatil tarifesi yok


def test_yon_verisi_olmayan_hat_eski_listeyle_gosterilir(client):
    r = client.get(f"/hat-detay/{bul(Hat, hat_kodu='2B').hat_id}")
    assert "Tüm duraklar" in r.text and "Çöşnük" in r.text


def test_olmayan_hat_ve_durak_listeye_yonlenir(client):
    assert client.get("/hat-detay/999").location == "/hatlar"
    assert client.get("/durak/999").location == "/duraklar"


def test_durak_detay_gecen_hatlar(client):
    r = client.get(f"/durak/{bul(Durak, durak_kodu='10001').durak_id}")
    assert "11A" in r.text and "2B" in r.text


def test_pasif_hat_listelenmez(client):
    assert "Pasif Hat" not in client.get("/hatlar").text


def test_taslak_duyuru_gorunmez(client):
    assert "Taslak" not in client.get("/duyurular").text
    assert client.get(f"/duyuru/{bul(Duyuru, baslik='Taslak').duyuru_id}").status_code == 404
    assert client.get(f"/duyuru/{bul(Duyuru, baslik='Yayındaki').duyuru_id}").status_code == 200


def test_arama(client):
    assert client.get("/ara?q=11a").location.startswith("/hat-detay/")
    assert "Sonuç bulunamadı" in client.get("/ara?q=zzzz").text


# ---------------- sıradaki kalkış

def test_siradaki_kalkis(app):
    hat_id = bul(Hat, hat_kodu="11A").hat_id
    carsamba = datetime(2026, 12, 23, 11, 30, tzinfo=ulasim.SAAT_DILIMI)
    k = ulasim.siradaki_kalkislar([hat_id], 3, carsamba)[hat_id, "Gidiş"]
    assert [(s.hour, dk) for s, dk in k] == [(12, 30), (18, 390)]
    assert not ulasim.siradaki_kalkislar([hat_id], 3, carsamba.replace(hour=23))[hat_id, "Gidiş"]
    assert ulasim.bugunun_gun_tipi(carsamba.replace(day=26)) == "Hafta Sonu"


# ---------------- rota bulucu

def _rotalar(a, b):
    return route_planner.direkt_rotalar(a, b)[0]


def test_rota_yonu_dogru_secer(app):
    gidis, donus = _rotalar("maliye", "masti")[0], _rotalar("MAŞTİ", "Maliye")[0]
    assert (gidis.hat.hat_kodu, gidis.yon, gidis.durak_sayisi) == ("11A", "Gidiş", 2)
    assert (donus.yon, donus.binis.durak_kodu) == ("Dönüş", "10003")


def test_rota_yonsuz_hat_kesin_degil(app):
    r = _rotalar("çöşnük", "maliye")[0]
    assert r.hat.hat_kodu == "2B" and not r.yon_kesin and r.yon is None


def test_rota_bulunamayan_durum(app):
    assert _rotalar("çöşnük", "maşti") == []
    assert route_planner.direkt_rotalar("zzz", "maşti") == ([], False, True)
    assert _rotalar("maliye", "maliye") == []


def test_nasil_giderim_sayfasi(client):
    assert "Aktarmasız 1 seçenek" in client.get("/nasil-giderim?nereden=maliye&nereye=maşti").text
    r = client.get("/nasil-giderim?nereden=<script>x</script>&nereye=maşti")
    assert "<script>x" not in r.text and "durak bulunamadı" in r.text


# ---------------- AI

def test_ai_cevabi_escape_edilir(client, monkeypatch):
    monkeypatch.setattr(ai_assistant, "oneri_al", lambda a, b: "<script>alert(1)</script>**kalın**\n* madde")
    html = gonder(client, "/ai-yol-tarifi", {"nereden": "<b>x</b>", "nereye": "B"}).text
    assert "<script>alert(1)" not in html and "&lt;script&gt;" in html and "<b>x</b>" not in html
    assert "kalın<br>• madde" in html


def test_ai_anahtari_yoksa_dugme_yok_ve_ayrinti_sizmaz(client):
    assert "Yapay zekâdan" not in client.get("/nasil-giderim?nereden=çöşnük&nereye=maşti").text
    html = gonder(client, "/ai-yol-tarifi", {"nereden": "A", "nereye": "B"}).text
    assert "alınamıyor" in html and "API" not in html


# ---------------- API

def test_api_duraklar_konumsuzu_atlar(client):
    veri = client.get("/api/duraklar").get_json()
    assert len(veri) == 3 and veri[0][1:] == ["Maliye Durağı", 38.3523, 38.3157]


def test_api_ara(client):
    veri = client.get("/api/ara?q=maliye").get_json()
    assert veri["duraklar"][0]["ad"] == "Maliye Durağı" and {h["kod"] for h in veri["hatlar"]} == {"11A", "2B"}
    assert client.get("/api/ara?q=maliye&tur=durak").get_json()["hatlar"] == []


def _yakin(client, **govde):
    return client.post("/api/yakin-duraklar", headers={"X-CSRFToken": csrf_token(client)}, **govde)


def test_api_yakin_duraklar(client):
    veri = _yakin(client, json={"lat": 38.3523, "lon": "38,3157"}).get_json()
    assert [d["ad"] for d in veri][:2] == ["Maliye Durağı", "İnönü Cad. 1"]
    assert veri[0]["mesafe"] == 0 and veri[0]["hatlar"] == ["2B", "11A"]
    assert 1350 < veri[1]["mesafe"] < 1450


def test_api_yakin_duraklar_gecersiz(client):
    r = _yakin(client, json={"lat": 41.0, "lon": 29.0})
    assert r.status_code == 400 and "Malatya" in r.get_json()["hata"]
    assert _yakin(client, json=[1]).status_code == 400
    assert client.post("/api/yakin-duraklar", json={"lat": 38.35, "lon": 38.31}).status_code == 400  # CSRF yok
    assert client.get("/api/yakin-duraklar").status_code == 405


# ---------------- başvurular

def test_basvuru_kaydedilir(client):
    veri = {"ad_soyad": "Ayşe", "basvuru_turu": "Şikayet", "konu": "K", "mesaj": "M", "telefon": "", "email": ""}
    assert gonder(client, "/bize-ulasin", veri).status_code == 302
    b = bul(SikayetTalep, konu="K")
    assert b.durum == "Beklemede" and b.telefon is None and f"B-{b.id}" in client.get("/bize-ulasin").text


@pytest.mark.parametrize("alan, deger", [("basvuru_turu", "Uydurma"), ("ad_soyad", "   "), ("email", "x"), ("konu", "k" * 151)])
def test_basvuru_gecersiz_400_ve_girilen_korunur(client, db, alan, deger):
    veri = {"ad_soyad": "Ayşe", "basvuru_turu": "Şikayet", "konu": "K", "mesaj": "uzun mesajım", alan: deger}
    r = gonder(client, "/bize-ulasin", veri)
    assert r.status_code == 400 and "uzun mesajım" in r.text
    assert db.session.query(SikayetTalep).count() == 0


def test_kayip_esya(client):
    veri = {"ad_soyad": "Ayşe", "telefon": "0532 123 45 67", "esya_turu": "Çanta", "aciklama": "Siyah", "kayip_tarihi": "2026-12-01"}
    assert gonder(client, "/kayip-esya-basvurusu", veri).status_code == 302
    assert bul(KayipEsya, esya_turu="Çanta").kayip_tarihi.month == 12
    veri["kayip_tarihi"] = "bozuk"
    assert gonder(client, "/kayip-esya-basvurusu", veri).status_code == 400


# ---------------- hatalar

def test_404_sayfasi_ve_api(client):
    r = client.get("/yok")
    assert r.status_code == 404 and "Sayfa bulunamadı" in r.text
    assert client.get("/api/yok").get_json()["hata"] and client.get("/test-db").status_code == 404


def test_500_ayrinti_sizdirmaz(app, client, monkeypatch):
    def patla(*a, **k):
        raise RuntimeError("host=gizli-sunucu password=ÇOKGİZLİ")
    monkeypatch.setattr(ulasim, "aktif_hatlar", patla)
    r = client.get("/hatlar")
    assert r.status_code == 500 and "Bir hata oluştu" in r.text
    assert "GİZLİ" not in r.text and "gizli-sunucu" not in r.text


def test_guvenlik_basliklari(client):
    b = client.get("/").headers
    assert b["X-Content-Type-Options"] == "nosniff" and b["X-Frame-Options"] == "SAMEORIGIN"


# ---------------- ana sayfa ve hava durumu

def test_ana_sayfa_videolu_giris(client):
    html = client.get("/").text
    for parca in ("video/giris.mp4", "video/giris.jpg", "Hat / Durak Arayın", "Nasıl Giderim", "Sonuçları Göster"):
        assert parca in html, parca
    assert client.get("/static/video/giris.jpg").status_code == 200
    assert "data-giris-video" not in client.get("/hatlar").text


@pytest.fixture
def hava_servisi(monkeypatch):
    monkeypatch.setattr(hava, "_bellek", {"veri": None, "sonraki": 0.0})
    cagri = []

    def kur(kod=0, hata=False):
        def ac(adres, timeout):
            cagri.append(adres)
            if hata:
                raise OSError("bağlantı yok")
            return io.BytesIO(json.dumps({"current": {"temperature_2m": 1.84, "weather_code": kod}}).encode())
        monkeypatch.setattr(hava.urllib.request, "urlopen", ac)
        return cagri
    return kur


def test_hava_durumu_onbelleklenir(client, hava_servisi):
    cagri = hava_servisi(71)
    assert client.get("/api/hava").get_json() == {"derece": 1.8, "aciklama": "Karlı", "simge": "kar"}
    client.get("/api/hava")
    assert len(cagri) == 1


def test_hava_servisi_cokunce_site_etkilenmez(client, hava_servisi):
    cagri = hava_servisi(hata=True)
    assert [client.get("/api/hava").status_code for _ in range(3)] == [503] * 3
    assert len(cagri) == 1 and client.get("/").status_code == 200
