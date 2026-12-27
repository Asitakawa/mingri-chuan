"""Use an isolated local database in development and require explicit production settings."""
from pathlib import Path
import os
import secrets
from urllib.parse import parse_qs, unquote, urlsplit

from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent
LOCAL = BASE_DIR.parent / ".local"
DEBUG = os.getenv("DJANGO_DEBUG", "1").lower() in {"1", "true", "yes"}
SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "")
if not SECRET_KEY and DEBUG:
    LOCAL.mkdir(parents=True, exist_ok=True)
    key = LOCAL / "dev-secret"
    if not key.exists():
        with key.open("x", encoding="ascii") as stream:
            stream.write(secrets.token_urlsafe(55))
        key.chmod(0o600)
    SECRET_KEY = key.read_text("ascii")
if not SECRET_KEY or (not DEBUG and len(SECRET_KEY) < 50):
    raise ImproperlyConfigured("Configure a private DJANGO_SECRET_KEY of at least 50 characters.")
ALLOWED_HOSTS = [h.strip() for h in os.getenv("DJANGO_ALLOWED_HOSTS", "127.0.0.1,localhost").split(",") if h.strip()]
CSRF_TRUSTED_ORIGINS = [v.strip() for v in os.getenv("DJANGO_CSRF_TRUSTED_ORIGINS", "http://127.0.0.1:3210,http://localhost:3210" if DEBUG else "").split(",") if v.strip()]
ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
INSTALLED_APPS = [
    "django.contrib.admin", "django.contrib.auth", "django.contrib.contenttypes",
    "django.contrib.sessions", "django.contrib.messages", "django.contrib.staticfiles",
    "rest_framework", "core",
]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]
TEMPLATES = [{
    "BACKEND": "django.template.backends.django.DjangoTemplates",
    "DIRS": [],
    "APP_DIRS": True,
    "OPTIONS": {"context_processors": [
        "django.template.context_processors.request",
        "django.contrib.auth.context_processors.auth",
        "django.contrib.messages.context_processors.messages",
    ]},
}]
DATABASE_URL = os.environ.get("DATABASE_URL", "").strip()
if DATABASE_URL:
    url = urlsplit(DATABASE_URL)
    if url.scheme not in {"postgres", "postgresql"} or not url.path.strip("/"):
        raise ImproperlyConfigured("DATABASE_URL must point to a PostgreSQL database.")
    DATABASES = {"default": {
        "ENGINE": "django.db.backends.postgresql", "NAME": unquote(url.path.lstrip("/")),
        "USER": unquote(url.username or ""), "PASSWORD": unquote(url.password or ""),
        "HOST": url.hostname, "PORT": url.port or 5432,
        "OPTIONS": {k:v[-1] for k,v in parse_qs(url.query).items() if k in {"sslmode","sslrootcert"}},
    }}
elif DEBUG:
    LOCAL.mkdir(exist_ok=True,parents=True)
    path = Path(os.environ.get("MINGRI_DB_PATH", LOCAL / "mingri.sqlite3")).resolve()
    if not path.is_relative_to(BASE_DIR.parent.resolve()):
        raise ImproperlyConfigured("Local dev DB must stay inside mingri-chuan/.")
    DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": path}}
else:
    raise ImproperlyConfigured("Production requires DATABASE_URL.")
LANGUAGE_CODE = "zh-hans"
TIME_ZONE = "Asia/Shanghai"
USE_I18N = USE_TZ = True
STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
MEDIA_URL = "/protected-media/"
MEDIA_ROOT = Path(os.environ.get("MINGRI_MEDIA_ROOT", LOCAL / "media"))
MINGRI_FOREGROUND_MODEL = Path(os.environ.get("MINGRI_FOREGROUND_MODEL", LOCAL / "models/u2netp.onnx"))
MINGRI_BANGUMI_DATA_FILE = os.environ.get("MINGRI_BANGUMI_DATA_FILE", "").strip()
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
SESSION_COOKIE_NAME = "mingri_session"
AUTHENTICATION_BACKENDS = ["core.permissions.OwnerBackend"]
CSRF_COOKIE_NAME = "mingri_csrf"
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_HTTPONLY = True
CSRF_COOKIE_SECURE = SESSION_COOKIE_SECURE = not DEBUG
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"
SECURE_SSL_REDIRECT = not DEBUG
if not DEBUG and os.getenv("DJANGO_TRUST_PROXY") == "1":
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_HSTS_SECONDS = 0 if DEBUG else 86400
# Apply HSTS to the configured host. Subdomain scope and preloading require a deployment decision.
SILENCED_SYSTEM_CHECKS = [] if DEBUG else ["security.W005", "security.W021"]
AUTH_PASSWORD_VALIDATORS = [
    {"NAME":"django.contrib.auth.password_validation."+validator} for validator in (
        "UserAttributeSimilarityValidator","MinimumLengthValidator","CommonPasswordValidator","NumericPasswordValidator"
    )
]
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": ["rest_framework.authentication.SessionAuthentication"],
    "DEFAULT_PERMISSION_CLASSES": ["core.permissions.IsOwner"],
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "DEFAULT_PAGINATION_CLASS": "core.pagination.ListPages",
    "PAGE_SIZE": 24,
    "DEFAULT_THROTTLE_RATES": {"postcards":"6/hour","login":"12/minute","lookup":"25/minute"},
    "NUM_PROXIES": 0,
}
DATA_UPLOAD_MAX_MEMORY_SIZE = 4 * 1024 * 1024
FILE_UPLOAD_MAX_MEMORY_SIZE = 2 * 1024 * 1024
BANGUMI_ACCESS_TOKEN = os.getenv("MINGRI_BANGUMI_ACCESS_TOKEN", "").strip()
BANGUMI_WRITE_ENABLED = os.getenv("MINGRI_BANGUMI_WRITE_ENABLED") == "1"
