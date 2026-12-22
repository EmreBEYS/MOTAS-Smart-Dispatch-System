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


def binlik(sayi):
    return f"{sayi or 0:,}".replace(",", ".")


def kur(app):
    app.add_template_filter(tarih)
    app.add_template_filter(ai_metin)
    app.add_template_filter(binlik)
    app.add_template_filter(tr_baslik)
    app.add_template_filter(guzergah_adi)
