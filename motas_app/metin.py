"""Türkçe metin yardımcıları."""
import re
import unicodedata

_KUCUK = str.maketrans("Iİ", "ıi")
_BUYUK = str.maketrans("ıi", "Iİ")
_SADE = str.maketrans("çğıöşüâîû", "cgiosuaiu")
_KISALTMALAR = {"TOKİ", "OSB", "MAŞTİ", "MASKİ", "DSİ", "SGK", "TRT", "PTT", "AVM", "MBB", "TEDAŞ", "İ.O", "AŞ"}
_KELIME_RE = re.compile(r"[^\W\d_]+(?:\.[^\W\d_]+)*\.?")


def tr_kucult(metin):
    return (metin or "").translate(_KUCUK).lower()


def sade(metin):
    """Arama anahtarı: küçük harf, Türkçe karaktersiz, noktalama yerine boşluk."""
    return " ".join(re.sub(r"[^\w]+", " ", tr_kucult(metin).translate(_SADE)).split())


def yer_temizle(metin, uzunluk=100):
    """Kullanıcının yazdığı yer adı: yalnızca harf, rakam ve durak adlarında geçen işaretler
    kalır; satır sonu, denetim karakteri ve biçimlendirme atılır."""
    metin = unicodedata.normalize("NFC", (metin or "")[:uzunluk * 4])
    return " ".join(re.sub(r"[^\w\s.,'’()/-]|_", " ", metin).split())[:uzunluk].strip()


def tr_baslik(metin):
    """TAMAMI BÜYÜK adları okunur hale getirir: 'ZAFER MAH.' -> 'Zafer Mah.'
    Kısaltmalara (TOKİ, M.B.B.) dokunmaz."""
    def cevir(m):
        k = m.group(0)
        if k.rstrip(".") in _KISALTMALAR or re.fullmatch(r"(?:[^\W\d_]\.)+[^\W\d_]?\.?", k):
            return k
        return ".".join(p[:1].translate(_BUYUK).upper() + tr_kucult(p[1:]) for p in k.split("."))
    return _KELIME_RE.sub(cevir, metin or "")


def hat_sira_anahtari(kod):
    """2A, 10Z, 150 doğal sırada gelsin."""
    m = re.match(r"(\d*)(.*)", kod or "")
    return int(m[1] or 99999), sade(m[2])


def guzergah_adi(hat_adi):
    """'10Z - ÇÖŞNÜK - ZAFER MAH.' -> 'Çöşnük – Zafer Mah.' (kod zaten ayrı gösterilir)."""
    ad = re.sub(r"^\d\S*\s*-\s+", "", (hat_adi or "").strip())
    return tr_baslik(re.sub(r"\s*-\s*", " – ", ad))
