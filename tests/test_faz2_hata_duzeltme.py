import os
import re

import pytest

import app as app_module
from tests.conftest import csrf_token

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _oku(*yol):
    return open(os.path.join(KOK, *yol), encoding="utf-8").read()


# ---------- bağlantı takibi için sahte DB ----------

class TakipliConn:
    def __init__(self, sonuc, patlat=False):
        self.sonuc = sonuc
        self.patlat = patlat
        self.kapandi = False
        self.cur = None

    def cursor(self, *a, **k):
        self.cur = TakipliCur(self)
        return self.cur

    def commit(self): pass
    def rollback(self): pass

    def close(self):
        self.kapandi = True


class TakipliCur:
    def __init__(self, conn):
        self.conn = conn
        self.kapandi = False
        self.sorgu = ""

    def execute(self, sql, params=()):
        if self.conn.patlat:
            raise RuntimeError("DB hatası")
        self.sorgu = " ".join(sql.split()).lower()

    def fetchall(self):
        return self.conn.sonuc.get("all", [])

    def fetchone(self):
        return self.conn.sonuc.get("one")

    def close(self):
        self.kapandi = True


@pytest.fixture
def takip(monkeypatch, app):
    kayit = {}

    def kur(sonuc=None, patlat=False):
        c = TakipliConn(sonuc or {}, patlat)
        kayit["conn"] = c
        monkeypatch.setattr(app_module, "get_db_connection", lambda: c)
        return c
    return kur


# ---------- 2.1 url_for ----------

def test_hat_bulunamadi_hatlar_sayfasina_yonlenir(client, takip):
    c = takip({"one": None})
    r = client.get("/hat-detay/999")
    assert r.status_code == 302
    assert r.headers["Location"].endswith("/hatlar")
    assert c.kapandi


def test_kodda_gecersiz_endpoint_yok():
    kaynak = _oku("app.py")
    app_module.app.url_map  # endpoint listesi
    endpoints = {r.endpoint for r in app_module.app.url_map.iter_rules()}
    for ad in re.findall(r'url_for\(\s*["\'](\w+)["\']', kaynak):
        assert ad in endpoints or ad == "static", f"url_for('{ad}') tanımsız endpoint"


def test_sablonlardaki_url_for_endpointleri_gecerli():
    endpoints = {r.endpoint for r in app_module.app.url_map.iter_rules()}
    gecersiz = []
    for dizin, _, dosyalar in os.walk(os.path.join(KOK, "templates")):
        for f in dosyalar:
            if not f.endswith(".html"):
                continue
            for ad in re.findall(r"url_for\(\s*['\"](\w+)['\"]", open(os.path.join(dizin, f), encoding="utf-8").read()):
                if ad not in endpoints:
                    gecersiz.append((f, ad))
    assert not gecersiz, gecersiz


# ---------- 2.2 AI sonuç şablonu ----------

def test_ai_sonuc_sayfasi_render_edilir(client, monkeypatch):
    monkeypatch.setattr(app_module, "openai_ulasim_cevabi_al", lambda a, b: "Önerilen Hat: 5\n* Direkt")
    app_module.app.config["WTF_CSRF_ENABLED"] = True
    token = csrf_token(client)
    r = client.post("/ai-yol-tarifi", data={"nereden": "A", "nereye": "B", "csrf_token": token})
    assert r.status_code == 200
    html = r.get_data(as_text=True)
    assert "Önerilen Hat: 5" in html and "A" in html and "B" in html
    assert "• Direkt" in html and "<br>" in html


def test_ai_cevabinda_xss_engellenir(client, monkeypatch):
    monkeypatch.setattr(app_module, "openai_ulasim_cevabi_al",
                        lambda a, b: "<script>alert(1)</script>**kalın**")
    app_module.app.config["WTF_CSRF_ENABLED"] = True
    token = csrf_token(client)
    html = client.post("/ai-yol-tarifi", data={"nereden": "<b>x</b>", "nereye": "B", "csrf_token": token}).get_data(as_text=True)
    assert "<script>alert(1)</script>" not in html
    assert "&lt;script&gt;" in html
    assert "<b>x</b>" not in html


def test_index_ai_cevabi_safe_kullanmaz():
    assert "| safe" not in _oku("templates", "index.html")


# ---------- 2.5 try/finally ----------

def test_public_hatlar_baglantiyi_kapatir(client, takip):
    c = takip({"all": []})
    assert client.get("/hatlar").status_code == 200
    assert c.kapandi and c.cur.kapandi


def test_public_hatlar_hatada_baglantiyi_kapatir_ve_sizdirmaz(client, takip):
    c = takip(patlat=True)
    r = client.get("/hatlar")
    assert r.status_code == 500 and "DB hatası" not in r.get_data(as_text=True)
    assert c.kapandi


def test_hat_detay_hatada_baglantiyi_kapatir(client, takip):
    c = takip(patlat=True)
    assert client.get("/hat-detay/1").status_code == 500
    assert c.kapandi


def test_bize_ulasin_hatada_baglantiyi_kapatir(app, client, takip):
    app.config["WTF_CSRF_ENABLED"] = True
    c = takip(patlat=True)
    token = csrf_token(client, "/bize-ulasin")
    r = client.post("/bize-ulasin", data={"ad_soyad": "A", "basvuru_turu": "Şikayet", "konu": "k",
                                          "mesaj": "m", "csrf_token": token})
    assert r.status_code == 500
    assert c.kapandi


def test_bize_ulasin_basarili_baglantiyi_kapatir(app, client, takip):
    app.config["WTF_CSRF_ENABLED"] = True
    c = takip()
    token = csrf_token(client, "/bize-ulasin")
    r = client.post("/bize-ulasin", data={"ad_soyad": "A", "basvuru_turu": "Şikayet", "konu": "k",
                                          "mesaj": "m", "csrf_token": token})
    assert r.status_code == 302
    assert c.kapandi


def test_tum_route_fonksiyonlarinda_finally_var():
    kaynak = _oku("app.py")
    bloklar = re.split(r"(?m)^(?=(?:@app\.route|def )\S)", kaynak)
    eksik = []
    for b in bloklar:
        m = re.search(r"(?m)^def (\w+)", b)
        if not m or m.group(1) in ("get_db_connection", "get_dict_cursor"):
            continue
        if ("get_db_connection()" in b or "get_dict_cursor()" in b) and "finally:" not in b:
            eksik.append(m.group(1))
    assert not eksik, eksik


# ---------- 2.3 schema.sql ----------

def test_schema_sql_kodun_kullandigi_tablolari_icerir():
    sql = _oku("database", "schema.sql").lower()
    kaynak = _oku("app.py").lower()
    kullanilan = set(re.findall(r"(?:from|join|into|update)\s+(?:public\.)?([a-z_]+)\b", kaynak))
    kullanilan &= {"users", "role", "hatlar", "duraklar", "hat_durak", "seferler", "otobusler",
                   "soforler", "duyurular", "sikayet_talepler", "kayip_esya_basvurulari"}
    assert len(kullanilan) >= 10
    for t in kullanilan:
        assert f"create table if not exists {t} " in sql or f"create table if not exists {t}(" in sql, t


def test_schema_sql_sozdizimi_gecerli():
    pglast = pytest.importorskip("pglast")
    assert pglast.parse_sql(_oku("database", "schema.sql"))


def test_schema_fk_ve_indeksler_var():
    sql = _oku("database", "schema.sql").lower()
    assert sql.count("references") >= 5
    assert sql.count("create index") + sql.count("create unique index") >= 5


# ---------- 2.4 requirements ----------

def test_requirements_sabitlenmis_ve_tam():
    satirlar = [l.strip() for l in _oku("requirements.txt").splitlines() if l.strip()]
    adlar = {re.split(r"[=<>;\s]", l)[0].lower() for l in satirlar}
    for gerekli in ("flask", "flask-wtf", "flask-limiter", "psycopg2-binary", "python-dotenv",
                    "openai", "pandas", "openpyxl", "gunicorn"):
        assert gerekli in adlar, gerekli
    assert all("==" in l for l in satirlar), "tüm sürümler sabitlenmeli"


# ---------- 2.6 / 2.7 ----------

def test_readme_kurulum_adimlari():
    r = _oku("README.md")
    assert "pip install -r requirements.txt" in r and "schema.sql" in r and ".env.example" in r


def test_env_example_var_ve_sir_icermez():
    e = _oku(".env.example")
    assert "SECRET_KEY=" in e
    assert not re.search(r"sk-[A-Za-z0-9]{10,}", e)


def test_gereksiz_dosyalar_temizlendi():
    for yol in ("doc", "duraklar_listesi.xlsx", "otobusler_listesi.xlsx", os.path.join("static", "js", "script.js")):
        assert not os.path.exists(os.path.join(KOK, yol)), yol
    assert "script.js" not in _oku("templates", "base.html")
