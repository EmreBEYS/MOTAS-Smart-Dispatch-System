import os
from dotenv import load_dotenv


# --------------------------------------------------
# BASE DIR + ENV
# --------------------------------------------------

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ENV_PATH = os.path.join(BASE_DIR, "ai.env")

load_dotenv(ENV_PATH)


def _env_bool(name, default):
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in ("1", "true", "yes", "on")


def _require_secret_key():
    """SECRET_KEY ortam değişkeninden zorunlu; varsayılan değer yoktur."""
    key = os.getenv("SECRET_KEY")
    if not key or not key.strip():
        raise RuntimeError(
            "SECRET_KEY ortam değişkeni tanımlı değil. ai.env dosyasına (veya "
            "ortam değişkenlerine) güçlü bir değer ekleyin. Örnek üretim: "
            "python -c \"import secrets; print(secrets.token_hex(32))\""
        )
    return key


# --------------------------------------------------
# CONFIG
# --------------------------------------------------

class Config:
    SECRET_KEY = _require_secret_key()

    SQLALCHEMY_DATABASE_URI = os.getenv("DATABASE_URL")

    SQLALCHEMY_TRACK_MODIFICATIONS = False

    OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")

    # Çerez güvenliği (1.6). Yerel http geliştirmede SESSION_COOKIE_SECURE=false
    # verilebilir; üretimde (https) varsayılan olan true kalmalıdır.
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SECURE = _env_bool("SESSION_COOKIE_SECURE", True)
    SESSION_COOKIE_SAMESITE = "Lax"

    # Yükleme boyutu sınırı (1.8) - video dahil toplam istek boyutu
    MAX_CONTENT_LENGTH = 100 * 1024 * 1024

    # Rate limit (1.7)
    RATELIMIT_ENABLED = _env_bool("RATELIMIT_ENABLED", True)
    RATELIMIT_STORAGE_URI = os.getenv("RATELIMIT_STORAGE_URI", "memory://")

    # CSRF (1.4)
    WTF_CSRF_TIME_LIMIT = None  # token oturum boyunca geçerli
