# 🗺️ MOTAŞ Smart Dispatch System – Yol Haritası

Durum: ⬜ Başlamadı · 🟦 Sürüyor · ✅ Bitti
Öncelik: 🔴 Kritik · 🟠 Yüksek · 🟡 Orta · 🟢 Düşük

---

## Faz 1 – Acil Güvenlik (Hafta 1) 🔴
**Hedef:** Projeyi güvenle yayınlanabilir hâle getirmek.

| # | İş | Öncelik | Durum |
|---|----|---------|-------|
| 1.1 | Şifreleri hash'le (`werkzeug.security`), `password` → `password_hash`, mevcut kullanıcılar için migrasyon betiği | 🔴 | ✅ |
| 1.2 | `debug=True` kaldır, `SECRET_KEY` ortam değişkeninden zorunlu olsun (varsayılan yok) | 🔴 | ✅ |
| 1.3 | `.gitignore` geri ekle (`ai.env`, `.env`, `__pycache__`, `exports/`); geçmişte sır sızıntısı varsa anahtarları yenile | 🔴 | ✅ |
| 1.4 | Silme rotalarını GET → POST yap, Flask-WTF ile CSRF koruması | 🔴 | ✅ |
| 1.5 | `/test-db` kaldır, ham `{e}` hata mesajlarını gizle, loglama ekle | 🟠 | ✅ |
| 1.6 | Çerez ayarları: `HttpOnly`, `Secure`, `SameSite=Lax` | 🟠 | ✅ |
| 1.7 | Giriş/kayıt ve `/ai-yol-tarifi` için rate limit (Flask-Limiter) | 🟠 | ✅ |
| 1.8 | Dosya yüklemede uzantı/MIME/boyut kontrolü, rastgele dosya adı | 🟠 | ✅ |

**Çıkış kriteri:** DB'de düz metin şifre yok, repoda sır yok, tüm yazma işlemleri CSRF korumalı.

---

## Faz 2 – Hata Düzeltme ve Temel Eksikler (Hafta 1–2) 🔴
| # | İş | Öncelik | Durum |
|---|----|---------|-------|
| 2.1 | `app.py:519` `url_for("hatlar")` → `public_hatlar` | 🔴 | ✅ |
| 2.2 | Eksik `templates/ai_yol_tarifi_sonuc.html` şablonunu oluştur | 🔴 | ✅ |
| 2.3 | `database/schema.sql` doldur (tablolar, FK, indeksler, örnek veri) | 🟠 | ✅ |
| 2.4 | `requirements.txt` tamamla ve sürümleri sabitle (`pandas`, `openpyxl`, `openai`, `python-dotenv`, `gunicorn`…) | 🟠 | ✅ |
| 2.5 | `try/finally` eksik route'ları düzelt (bağlantı sızıntısı) | 🟠 | ✅ |
| 2.6 | `.env.example` ve README'ye kurulum adımları | 🟡 | ✅ |
| 2.7 | Boş `static/js/script.js`, kök dizindeki kopya Excel'ler ve `doc` dosyasını temizle | 🟢 | ✅ |

---

## Faz 3 – Konum Verisi ve Harita (Hafta 2–3) 🟠
**Hedef:** Hat ve durak konum eksiğini kapatmak.

| # | İş | Öncelik | Durum |
|---|----|---------|-------|
| 3.1 | Koordinat doğrulama (sayı + Malatya sınırları, virgül/nokta) | 🟠 | ✅ |
| 3.2 | Gerçek durak verisi: OSM Overpass / belediye listesi → toplu içe aktarma (CSV/Excel) | 🟠 | ✅ |
| 3.3 | Her hat için durak sırasını tamamla (`hat_durak`), eksik hat/durak raporu | 🟠 | ✅ |
| 3.4 | Leaflet + OpenStreetMap: durak haritası, hat güzergâhı çizgisi | 🟠 | ✅ |
| 3.5 | "Yakınımdaki durak" (tarayıcı konumu + mesafe sorgusu; ileride PostGIS) | 🟡 | ✅ |
| 3.6 | Admin panelde haritadan tıklayarak durak ekleme/konum seçme | 🟡 | ✅ |
| 3.7 | Hat güzergâhı için OSRM veya GTFS `shapes` ile gerçek yol çizgisi | 🟢 | ✅ |

**Çıkış kriteri:** Her aktif durağın doğrulanmış koordinatı var, her hat haritada görünüyor.

**Sonuç (22.12.2026):** 3.920 aktif durağın 3.916'sının koordinatı var (kaynak: motas.com.tr hat ve durak sayfaları), 98 hattın tamamı haritada.
Açık kalanlar (Admin → Konum Raporu'ndan izlenir):
- Resmi kaynakta bulunmayan 4 durak konumsuz: 10058, 10782, 11873, 12047.
- 150, 150Y ve 16M artık resmi listede yok; eski durak sırasıyla, yaklaşık (kesikli) çizgiyle gösteriliyor. 260'ın dönüş çizgisi de yaklaşık.
- Resmi listedeki 30 hat varyantı (ör. 18A-Ç, 2C, 7A, 8B) veritabanında ayrı hat olarak yok.

---

## Faz 4 – Mimari Düzenleme (Hafta 3–5) 🟡
| # | İş | Öncelik | Durum |
|---|----|---------|-------|
| 4.1 | `app.py` → app factory + blueprint (`public`, `auth`, `admin`, `api`) | 🟡 | ✅ |
| 4.2 | SQLAlchemy modelleri + Flask-Migrate (README ile kodu uyumlu hâle getir) | 🟡 | ✅ |
| 4.3 | Servis katmanı: `route_planner`, `ai_assistant`, `export` | 🟡 | ✅ |
| 4.4 | Bağlantı havuzu, merkezi hata sayfaları (404/500) | 🟡 | ✅ |
| 4.5 | `roles` tablosu, admin işlemleri için audit log | 🟢 | ✅ |
| 4.6 | Dockerfile + docker-compose (app + PostgreSQL) | 🟡 | ✅ |

**Sonuç (22.12.2026):** `app.py` 3.376 satırdan fabrika + 4 blueprint + servis katmanına bölündü; şema artık migrasyonlarla yönetiliyor.
Arayüz de yenilendi: yön kontrollü direkt rota, sıradaki kalkışlar, Türkçe karakter duyarsız arama, gerçek sayılarla gösterge paneli, kayıp eşya yönetimi.
- Direkt rota (5.1) ve AI'nin yalnızca aktarma önerisi için kullanılması (5.4) kısmen hazır; aktarmalı rota Faz 5'te.
- Docker imajı bu ortamda derlenip denenemedi (Docker kurulu değil).

---

## Faz 5 – Akıllı Rota Motoru (Hafta 5–7) 🟠
**Hedef:** "Smart" kısmını gerçekten akıllı yapmak.

| # | İş | Öncelik | Durum |
|---|----|---------|-------|
| 5.1 | Durak–hat grafı; yön kontrollü direkt rota | 🟠 | ✅ |
| 5.2 | Aktarmalı rota (en az aktarma / en kısa süre) | 🟠 | ✅ |
| 5.3 | Yürüme mesafesi ve sefer saatine göre sıradaki kalkış | 🟡 | ✅ |
| 5.4 | OpenAI yalnızca sonucu doğal dille anlatsın; güzergâhı motor üretsin (uydurma riski biter) | 🟠 | ✅ |
| 5.5 | Girdi sınırlama ve prompt injection önlemi | 🟡 | ✅ |

**Sonuç (23.12.2026):** Rotayı artık yalnızca kendi motorumuz (RAPTOR) üretiyor: en çok 2 aktarma, 400 m'ye kadar yürüme, sefer saatine ve gün tipine göre kalkış, gece yarısını aşan seferler. Sonuçlar bağımsız bir Dijkstra uygulamasıyla 1.000'den fazla gerçek sorguda birebir aynı çıktı; ortanca yanıt yaklaşık 60 ms.
- AI yalnızca hazır planı anlatır; kullanıcının yazdığı metin modele gitmez, planda olmayan hat/saat içeren yanıt atılır. Gerçek bir OpenAI anahtarıyla denenmedi.
- Ara durak saatleri mesafeden tahmindir (veride durağa varış saati yok). Resmî tatiller algılanmaz.
- Eksik veri: 150, 150Y ve 16M yön bilgisi olmadığından, 2YK dönüşü tarifesi olmadığından saatli aramaya girmez. 16B ve 44Ü'nün dönüş kalkışları kullanılmaz.

---

## Faz 6 – Kalite ve Yayın (Paralel, Hafta 3 → ) 🟡
| # | İş | Öncelik | Durum |
|---|----|---------|-------|
| 6.1 | pytest: giriş/kayıt, yetki, rota motoru, koordinat doğrulama | 🟡 | ⬜ |
| 6.2 | GitHub Actions: ruff + pytest | 🟡 | ⬜ |
| 6.3 | gunicorn + reverse proxy, HTTPS, ortam ayrımı (dev/prod) | 🟡 | ⬜ |
| 6.4 | README (TR/EN), mimari diyagramı, güncel ekran görüntüleri | 🟢 | ✅ |

---

## Faz 7 – Yeni Özellikler (Sonraki Dönem) 🟢
- Canlı araç takibi ve durakta tahmini varış süresi
- Yoğunluk tahmini (saat/gün bazlı) ve sevk önerisi
- Dispatch paneli: gecikme, boşta araç, şoför çalışma süresi uyarıları
- Şikâyet takibi: durum akışı, takip numarası, hat/durağa bağlama
- Duyuru bildirimleri (e-posta/push)
- GTFS dışa aktarım (açık veri)
- Erişilebilirlik (engelli erişimli araç/durak işareti, TR/EN dil desteği)

---

## Zaman Çizelgesi (özet)

```
Hafta:  1    2    3    4    5    6    7    8+
Faz 1  ████
Faz 2  ░███
Faz 3       ████ ████
Faz 4            ░███ ████ ████
Faz 5                      ░███ ████ ████
Faz 6            ░░░░ ░░░░ ░░░░ ░░░░ ░░░░
Faz 7                                     ████→
```

## Açık Kararlar
1. Durak/hat verisinin kaynağı: OpenStreetMap mi, belediyeden resmi liste mi?
2. Yayın ortamı: yerel demo mu, gerçek sunucu mu? (Faz 6.3 buna göre şekillenir)
3. Canlı takip için donanım/GPS verisi erişilebilir mi, yoksa simülasyon mu?
