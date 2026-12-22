"""Merkezi hata sayfaları. Ham hata metni hiçbir zaman kullanıcıya gösterilmez."""
from flask import current_app, jsonify, render_template, request
from flask_wtf.csrf import CSRFError
from werkzeug.exceptions import HTTPException

from .extensions import db

MESAJLAR = {
    400: ("Geçersiz istek", "Gönderilen bilgiler işlenemedi. Sayfayı yenileyip tekrar deneyin."),
    403: ("Bu sayfaya yetkiniz yok", "Bu bölüm yalnızca yetkili hesaplara açık."),
    404: ("Sayfa bulunamadı", "Aradığınız sayfa taşınmış veya kaldırılmış olabilir."),
    405: ("Bu işlem yapılamaz", "Bu adres bu şekilde kullanılamıyor."),
    413: ("Dosya çok büyük", "Yüklediğiniz dosya izin verilen boyutu aşıyor."),
    429: ("Çok fazla istek", "Kısa sürede çok fazla istek gönderdiniz. Biraz bekleyip tekrar deneyin."),
    500: ("Bir hata oluştu", "Sorun kaydedildi. Lütfen daha sonra tekrar deneyin."),
}


def _yanit(kod, baslik=None, mesaj=None):
    varsayilan = MESAJLAR.get(kod, MESAJLAR[500] if kod >= 500 else MESAJLAR[400])
    baslik, mesaj = baslik or varsayilan[0], mesaj or varsayilan[1]
    if request.path.startswith("/api/"):
        return jsonify(hata=mesaj), kod
    return render_template("hata.html", kod=kod, baslik=baslik, mesaj=mesaj), kod


def kur(app):
    @app.errorhandler(CSRFError)
    def csrf_hatasi(e):
        current_app.logger.warning("CSRF doğrulaması başarısız: %s", e.description)
        return _yanit(400, "Oturum doğrulanamadı", "Sayfayı yenileyip tekrar deneyin.")

    @app.errorhandler(HTTPException)
    def http_hatasi(e):
        if e.code is None or e.code < 400:
            return e
        return _yanit(e.code)

    @app.errorhandler(Exception)
    def beklenmeyen_hata(e):
        current_app.logger.exception("Beklenmeyen hata: %s %s", request.method, request.path)
        db.session.rollback()
        return _yanit(500)
