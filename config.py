import os

from dotenv import load_dotenv

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
load_dotenv(os.path.join(BASE_DIR, "ai.env"))

# README ve .env.example'da geçen, herkesin bildiği örnek değerler
ORNEK_DEGERLER = {"your_secret_key", "your_openai_api_key", "changeme"}


def _env_bool(name, default):
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in ("1", "true", "yes", "on")


def _secret_key():
    """SECRET_KEY ortam değişkeninden zorunlu; varsayılan değer yoktur."""
    key = (os.getenv("SECRET_KEY") or "").strip()
    uretim = 'python -c "import secrets; print(secrets.token_hex(32))"'
    if not key:
        raise RuntimeError(
            "SECRET_KEY ortam değişkeni tanımlı değil. ai.env dosyasına (veya "
            f"ortam değişkenlerine) güçlü bir değer ekleyin. Örnek üretim: {uretim}")
    if key in ORNEK_DEGERLER and _env_bool("SESSION_COOKIE_SECURE", True):
        # Örnek anahtarla yayına çıkılırsa herkes sahte admin oturumu imzalayabilir
        raise RuntimeError(
            "SECRET_KEY, belgelerdeki örnek değerle aynı; üretimde kullanılamaz. "
            f"Yeni değer: {uretim}")
    return key


def _db_uri():
    uri = os.getenv("DATABASE_URL") or None
    # Sürücü açıkça psycopg2 (SQLAlchemy 2.1'in varsayılanı psycopg 3'tür);
    # bazı barındırıcıların verdiği postgres:// öneki de kabul edilir
    for onek in ("postgresql://", "postgres://"):
        if uri and uri.startswith(onek):
            return "postgresql+psycopg2://" + uri[len(onek):]
    return uri


def _openai_key():
    key = (os.getenv("OPENAI_API_KEY") or "").strip()
    return None if key in ORNEK_DEGERLER else key or None


class Config:
    SECRET_KEY = _secret_key()

    SQLALCHEMY_DATABASE_URI = _db_uri()
    # Bağlantı havuzu: kopmuş bağlantılar kullanılmadan önce sınanır
    SQLALCHEMY_ENGINE_OPTIONS = {
        "pool_size": int(os.getenv("DB_POOL_SIZE", "5")),
        "max_overflow": int(os.getenv("DB_MAX_OVERFLOW", "5")),
        "pool_timeout": 10,
        "pool_recycle": 1800,
        "pool_pre_ping": True,
    }

    OPENAI_API_KEY = _openai_key()
    OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4.1-mini")

    # Yerel http geliştirmede SESSION_COOKIE_SECURE=false verilebilir;
    # üretimde (https) varsayılan olan true kalmalıdır.
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SECURE = _env_bool("SESSION_COOKIE_SECURE", True)
    SESSION_COOKIE_SAMESITE = "Lax"

    # Video dahil toplam istek boyutu
    MAX_CONTENT_LENGTH = 100 * 1024 * 1024
    DUYURU_KLASORU = os.path.join(BASE_DIR, "static", "image", "duyurular")

    RATELIMIT_ENABLED = _env_bool("RATELIMIT_ENABLED", True)
    RATELIMIT_STORAGE_URI = os.getenv("RATELIMIT_STORAGE_URI", "memory://")

    WTF_CSRF_TIME_LIMIT = None  # token oturum boyunca geçerli
