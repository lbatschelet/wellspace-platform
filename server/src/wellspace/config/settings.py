from pathlib import Path

from wellspace.config import environment as env

REPOSITORY = Path(__file__).resolve().parents[4]

DEBUG = env.flag("WELLSPACE_DEBUG", default=False)
SECRET_KEY = env.text("WELLSPACE_SECRET_KEY", "only-for-development" if DEBUG else None)
ALLOWED_HOSTS = env.words("WELLSPACE_HOSTS", "localhost,127.0.0.1")
PUBLIC_URL = env.text("WELLSPACE_PUBLIC_URL", "http://localhost:8080").rstrip("/")
CSRF_TRUSTED_ORIGINS = [PUBLIC_URL]

INSTALLED_APPS = [
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "wellspace.common",
    "wellspace.accounts",
    "wellspace.projects",
    "wellspace.wording",
    "wellspace.files",
    "wellspace.places",
    "wellspace.surveys",
    "wellspace.answers",
    "wellspace.config",
]

MIDDLEWARE = [
    "wellspace.common.lock.OneProjectPerRequest",
    "django.middleware.security.SecurityMiddleware",
    "wellspace.web.headers.SecurityHeaders",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
]

ROOT_URLCONF = "wellspace.config.urls"
WSGI_APPLICATION = "wellspace.config.wsgi.application"
TEMPLATES: list[dict[str, object]] = []

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "HOST": env.text("WELLSPACE_DB_HOST", "localhost"),
        "PORT": env.text("WELLSPACE_DB_PORT", "5432"),
        "NAME": env.text("WELLSPACE_DB_NAME", "wellspace"),
        "USER": env.text("WELLSPACE_DB_USER", "wellspace"),
        "PASSWORD": env.text("WELLSPACE_DB_PASSWORD", "wellspace" if DEBUG else None),
        "CONN_MAX_AGE": 60,
        "CONN_HEALTH_CHECKS": True,
    }
}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

AUTH_USER_MODEL = "accounts.User"
PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.Argon2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2PasswordHasher",
]
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
        "OPTIONS": {"min_length": 12},
    },
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
]

HTTPS = PUBLIC_URL.startswith("https://")
SESSION_COOKIE_AGE = 60 * 60 * 24 * 14
SESSION_COOKIE_SECURE = HTTPS
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SECURE = HTTPS
CSRF_COOKIE_SAMESITE = "Lax"
SECURE_HSTS_SECONDS = 60 * 60 * 24 * 365 if HTTPS else 0
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"
BEHIND_PROXY = env.flag("WELLSPACE_BEHIND_PROXY", default=False)
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https") if BEHIND_PROXY else None
# How many proxies we run ourselves. Only they are believed when they name a visitor's address.
TRUSTED_PROXIES = int(env.text("WELLSPACE_TRUSTED_PROXIES", "0"))

LANGUAGE_CODE = "en"
TIME_ZONE = "UTC"
USE_TZ = True

DATA = env.folder("WELLSPACE_DATA", REPOSITORY / "data")
CONTRACTS = env.folder("WELLSPACE_CONTRACTS", REPOSITORY / "contracts")
WEB = env.folder("WELLSPACE_WEB", REPOSITORY / "web" / "apps")
EXAMPLES = env.folder("WELLSPACE_EXAMPLES", REPOSITORY / "examples")
# The account that publishes the examples. Empty on every platform with real studies.
EXAMPLES_BY = env.optional("WELLSPACE_EXAMPLES_BY")
STATIC_URL = "/static/"

DATA_UPLOAD_MAX_MEMORY_SIZE = 2 * 1024 * 1024
MAX_MODEL_BYTES = 30 * 1024 * 1024
FILE_UPLOAD_PERMISSIONS = 0o640

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "root": {"handlers": ["console"], "level": "INFO"},
}
