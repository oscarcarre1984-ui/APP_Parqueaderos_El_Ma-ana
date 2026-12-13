"""Configuración de la aplicación. Los secretos se leen del entorno, nunca del código."""
import os
import secrets
from datetime import timedelta
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
INSTANCE_DIR = BASE_DIR / "instance"


def _load_secret_key() -> str:
    """SECRET_KEY desde el entorno; si no existe se genera y persiste (0600) en instance/."""
    env_key = os.environ.get("SECRET_KEY")
    if env_key:
        return env_key
    INSTANCE_DIR.mkdir(parents=True, exist_ok=True)
    key_file = INSTANCE_DIR / "secret_key"
    if not key_file.exists():
        key_file.write_text(secrets.token_hex(32))
        key_file.chmod(0o600)
    return key_file.read_text().strip()


def _load_field_key() -> bytes:
    """Clave Fernet para cifrar datos personales en reposo (env FIELD_ENCRYPTION_KEY o archivo 0600)."""
    env_key = os.environ.get("FIELD_ENCRYPTION_KEY")
    if env_key:
        return env_key.encode()
    from cryptography.fernet import Fernet

    INSTANCE_DIR.mkdir(parents=True, exist_ok=True)
    key_file = INSTANCE_DIR / "field_key"
    if not key_file.exists():
        key_file.write_bytes(Fernet.generate_key())
        key_file.chmod(0o600)
    return key_file.read_bytes().strip()


class Config:
    SECRET_KEY = _load_secret_key()
    FIELD_ENCRYPTION_KEY = _load_field_key()
    SQLALCHEMY_DATABASE_URI = os.environ.get(
        "DATABASE_URL", f"sqlite:///{INSTANCE_DIR / 'parqueaderos.db'}"
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    TIMEZONE = os.environ.get("APP_TIMEZONE", "America/Bogota")
    BACKUP_DIR = os.environ.get("BACKUP_DIR", str(BASE_DIR / "backups"))
    BACKUP_KEEP = int(os.environ.get("BACKUP_KEEP", "14"))
    BRANDING_DIR = os.environ.get("BRANDING_DIR", str(INSTANCE_DIR / "branding"))

    # Sesión y cookies
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = os.environ.get("FORCE_HTTPS", "0") == "1"
    PERMANENT_SESSION_LIFETIME = timedelta(minutes=int(os.environ.get("SESSION_MINUTES", "30")))
    SESSION_REFRESH_EACH_REQUEST = True
    REMEMBER_COOKIE_HTTPONLY = True
    REMEMBER_COOKIE_SECURE = SESSION_COOKIE_SECURE
    WTF_CSRF_TIME_LIMIT = None

    # Bloqueo por intentos fallidos
    MAX_FAILED_LOGINS = 5
    LOCKOUT_MINUTES = 15

    # Integraciones futuras (deshabilitadas si no se configuran)
    DEVICE_API_KEY_SHA256 = os.environ.get("DEVICE_API_KEY_SHA256", "")  # LPR / QR / barreras
    PAYMENT_WEBHOOK_SECRET = os.environ.get("PAYMENT_WEBHOOK_SECRET", "")  # pasarela de pagos

    PER_PAGE = 25


class TestConfig(Config):
    TESTING = True
    SECRET_KEY = "test-only-key"
    BACKUP_DIR = "/tmp/parqueaderos_test_backups"
    BRANDING_DIR = "/tmp/parqueaderos_test_branding"
    SQLALCHEMY_DATABASE_URI = "sqlite://"
    WTF_CSRF_ENABLED = False
    SESSION_COOKIE_SECURE = False
