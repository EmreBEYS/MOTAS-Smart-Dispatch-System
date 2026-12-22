"""Malatya'nın anlık hava durumu (Open-Meteo; anahtar gerektirmez).

İstek sunucudan ve sabit koordinatla yapılır; ziyaretçi bilgisi gönderilmez.
"""
import json
import threading
import time
import urllib.request

from flask import current_app

ADRES = ("https://api.open-meteo.com/v1/forecast?latitude=38.35&longitude=38.31"
         "&current=temperature_2m,weather_code&timezone=Europe%2FIstanbul")
SURE = 15 * 60
HATA_BEKLEME = 2 * 60

# WMO hava kodu üst sınırı -> (açıklama, simge)
KODLAR = ((0, "Açık", "gunes"), (2, "Parçalı bulutlu", "bulut"), (3, "Kapalı", "bulut"), (48, "Sisli", "bulut"),
          (57, "Çiseleme", "yagmur"), (67, "Yağmurlu", "yagmur"), (77, "Karlı", "kar"), (82, "Sağanak", "yagmur"),
          (86, "Kar sağanağı", "kar"), (99, "Fırtınalı", "yagmur"))

_kilit = threading.Lock()
_bellek = {"veri": None, "sonraki": 0.0}


def _getir():
    with urllib.request.urlopen(ADRES, timeout=3) as yanit:
        simdiki = json.load(yanit)["current"]
    aciklama, simge = next((a, s) for sinir, a, s in KODLAR if simdiki["weather_code"] <= sinir)
    return {"derece": round(simdiki["temperature_2m"], 1), "aciklama": aciklama, "simge": simge}


def durum():
    """Önbellekli hava durumu; servis hiç yanıt vermediyse None."""
    if time.monotonic() >= _bellek["sonraki"] and _kilit.acquire(blocking=False):
        try:
            _bellek.update(veri=_getir(), sonraki=time.monotonic() + SURE)
        except Exception:
            current_app.logger.warning("Hava durumu alınamadı", exc_info=True)
            _bellek.update(veri=None, sonraki=time.monotonic() + HATA_BEKLEME)
        finally:
            _kilit.release()
    return _bellek["veri"]
