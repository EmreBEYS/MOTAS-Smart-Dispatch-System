"""Yüklenen görsel/video doğrulama ve rastgele adla kaydetme."""
import os
import uuid

from flask import current_app

IZINLI = {
    "gorsel": ({".png", ".jpg", ".jpeg", ".gif", ".webp"}, "image/"),
    "video": ({".mp4", ".webm"}, "video/"),
}


class DosyaHatasi(ValueError):
    def __init__(self, mesaj):
        super().__init__(mesaj)
        self.mesaj = mesaj


def _imza_gecerli(bas, ext):
    """Dosyanın ilk baytlarına bakarak içeriğin uzantıyla uyumunu doğrular."""
    return {
        ".png": bas.startswith(b"\x89PNG\r\n\x1a\n"),
        ".jpg": bas.startswith(b"\xff\xd8\xff"),
        ".jpeg": bas.startswith(b"\xff\xd8\xff"),
        ".gif": bas[:6] in (b"GIF87a", b"GIF89a"),
        ".webp": bas[:4] == b"RIFF" and bas[8:12] == b"WEBP",
        ".mp4": bas[4:8] == b"ftyp",
        ".webm": bas.startswith(b"\x1a\x45\xdf\xa3"),
    }.get(ext, False)


def guvenli_kaydet(dosya, tur):
    """Dosyayı doğrular, kaydeder ve static klasörüne göre yolunu döndürür."""
    uzantilar, mime = IZINLI[tur]
    ext = os.path.splitext(dosya.filename or "")[1].lower()
    if ext not in uzantilar:
        raise DosyaHatasi(f"Geçersiz dosya uzantısı. İzin verilenler: {', '.join(sorted(uzantilar))}")
    if not (dosya.mimetype or "").startswith(mime):
        raise DosyaHatasi("Dosya türü geçersiz.")
    bas = dosya.stream.read(16)
    dosya.stream.seek(0)
    if not _imza_gecerli(bas, ext):
        raise DosyaHatasi("Dosya içeriği uzantısıyla uyuşmuyor.")
    klasor = current_app.config["DUYURU_KLASORU"]
    os.makedirs(klasor, exist_ok=True)
    ad = f"{uuid.uuid4().hex}{ext}"
    dosya.save(os.path.join(klasor, ad))
    return f"image/duyurular/{ad}"
