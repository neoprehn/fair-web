"""Django settings for fair-web."""

from pathlib import Path

import environ


BASE_DIR = Path(__file__).resolve().parent.parent

env = environ.Env(
    DEBUG=(bool, False),
    ALLOWED_HOSTS=(list, ["localhost", "127.0.0.1"]),
)
environ.Env.read_env(BASE_DIR / ".env")

SECRET_KEY = env("SECRET_KEY")
DEBUG = env("DEBUG")
ALLOWED_HOSTS = env("ALLOWED_HOSTS")

# Hinter dem Plesk/nginx-Reverse-Proxy terminiert TLS, und gunicorn wird per
# HTTP-Socket angesprochen. Ohne diese Einstellungen hält Django die Anfrage
# für http:// und lehnt HTTPS-POSTs als CSRF-Fehler ab ("CSRF verification failed").
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
CSRF_TRUSTED_ORIGINS = env.list(
    "CSRF_TRUSTED_ORIGINS",
    default=[f"https://{h}" for h in ALLOWED_HOSTS if h not in ("localhost", "127.0.0.1", "*")],
)

# --- Sicherheits-Header (immer aktiv; reine Antwort-Header, brechen lokal nichts) ---
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"
X_FRAME_OPTIONS = "DENY"

# --- HTTPS-Härtung: standardmäßig AUS, nur per SECURE_HTTPS=True in der .env
# aktivieren – UND ERST, wenn der Proxy X-Forwarded-Proto korrekt weitergibt
# (request.is_secure() == True). Sonst Redirect-Schleife (SSL_REDIRECT) bzw.
# nicht gesetzte Secure-Cookies. ---
SECURE_HTTPS = env.bool("SECURE_HTTPS", default=False)

# --- Content-Security-Policy (config/csp.py). Betriebsart per CSP_MODE in der .env:
# "off" | "report-only" (Standard: blockiert nichts, Verstöße nur in der
# Browser-Konsole) | "enforce". Erst nach Kontrolle der Konsole auf "enforce". ---
CSP_MODE = env.str("CSP_MODE", default="report-only")

if SECURE_HTTPS:
    SECURE_SSL_REDIRECT = True
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_HSTS_SECONDS = 31536000  # 1 Jahr
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    # SECURE_HSTS_PRELOAD bewusst aus (Preload ist eine langfristige Festlegung).


INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.humanize",
    "apps.szenarien",
    "apps.cam",
    "apps.berechnung",
    "apps.auswertung",
    "apps.export",
    "apps.admin_bereich",
    "apps.konten",
    "axes",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "config.csp.CspMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "apps.konten.middleware.LoginRequiredMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "apps.admin_bereich.middleware.WaehrungLocaleMiddleware",
    "axes.middleware.AxesMiddleware",
]

AUTHENTICATION_BACKENDS = [
    "axes.backends.AxesBackend",
    "django.contrib.auth.backends.ModelBackend",
]

# --- Brute-Force-Schutz (django-axes): sperrt nach mehreren falschen
# Login-Versuchen IP+Username-Kombination temporär. ---
AXES_FAILURE_LIMIT = 5
AXES_COOLOFF_TIME = 1  # Stunde
AXES_LOCKOUT_PARAMETERS = ["username", "ip_address"]
AXES_RESET_ON_SUCCESS = True

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "apps.admin_bereich.context_processors.waehrung",
                "config.csp.csp",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"


DATABASES = {
    "default": env.db("DATABASE_URL"),
}

# MySQL/MariaDB-spezifische Optionen nur setzen, wenn auch wirklich MySQL
# genutzt wird. So funktionieren Tests gegen SQLite (siehe conftest.py).
if "mysql" in DATABASES["default"]["ENGINE"]:
    DATABASES["default"]["OPTIONS"] = {
        "charset": "utf8mb4",
        "init_command": "SET sql_mode='STRICT_TRANS_TABLES'",
    }


AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]


LOGIN_URL = "/accounts/login/"
LOGIN_REDIRECT_URL = "/"
LOGOUT_REDIRECT_URL = "/accounts/login/"

LANGUAGE_CODE = "de"
TIME_ZONE = "Europe/Berlin"
USE_I18N = True
USE_TZ = True
# Deutsches Zahlenformat: Komma als Dezimaltrennung, Punkt als Tausendertrennung.
USE_THOUSAND_SEPARATOR = True


STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STATICFILES_DIRS = [BASE_DIR / "static"]

MEDIA_URL = "media/"
MEDIA_ROOT = BASE_DIR / "media"


DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
