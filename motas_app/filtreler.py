from datetime import datetime

import markupsafe

from .metin import guzergah_adi, tr_baslik

AYLAR = ("Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz",
         "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık")


def tarih(deger, saatli=False):
    if not deger:
        return "-"
    metin = f"{deger.day} {AYLAR[deger.month - 1]} {deger.year}"
    if saatli and isinstance(deger, datetime):
        metin += f" {deger:%H:%M}"
    return metin


def ai_metin(metin):
    """AI cevabını HTML-escape eder, sonra basit biçimlendirme uygular (XSS'e kapalı)."""
    guvenli = str(markupsafe.escape((metin or "").strip()))
    return markupsafe.Markup(guvenli.replace("**", "").replace("* ", "• ").replace("\n", "<br>"))


def saat(dakika, yuvarla="asagi"):
    """Sorgu gününün 00:00'ından dakika -> 'SS:DD'; ertesi güne sarkan saatte 'yarın' eklenir."""
    dk = int(-(-dakika // 1)) if yuvarla == "yukari" else int(dakika // 1)
    return f"{dk // 60 % 24:02d}:{dk % 60:02d}" + (" (ertesi gün)" if dk >= 1440 else "")


def binlik(sayi):
    return f"{sayi or 0:,}".replace(",", ".")


def kur(app):
    app.add_template_filter(tarih)
    app.add_template_filter(ai_metin)
    app.add_template_filter(binlik)
    app.add_template_filter(saat)
    app.add_template_filter(tr_baslik)
    app.add_template_filter(guzergah_adi)
