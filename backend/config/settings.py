"""
Django settings for the University Lost and Found backend.

Anything that changes from one computer to another (secret key, database
password, e-mail account, React address ...) is read from a ".env" file in the
project folder. Copy ".env.example" to ".env" and edit it.
"""
import os
import sys
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent

load_dotenv(BASE_DIR / ".env")


def env_bool(name, default=False):
    return os.getenv(name, str(default)).strip().lower() in ("1", "true", "yes", "on")


def env_list(name, default=""):
    return [v.strip() for v in os.getenv(name, default).split(",") if v.strip()]


# --- Core ------------------------------------------------------------------

SECRET_KEY = os.getenv("SECRET_KEY")
if not SECRET_KEY:
    raise ImproperlyConfigured(
        "SECRET_KEY is missing. Copy .env.example to .env and set a value."
    )

DEBUG = env_bool("DEBUG", False)

if not DEBUG and SECRET_KEY.startswith("change-this"):
    raise ImproperlyConfigured(
        "SECRET_KEY still has the example value. Make a real one (see .env.example)."
    )
ALLOWED_HOSTS = env_list("ALLOWED_HOSTS", "localhost,127.0.0.1")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    # Third-party
    "rest_framework",
    "rest_framework.authtoken",
    "corsheaders",
    # Our apps
    "accounts",
    "items",
    "claims",
    "audit",
]

MIDDLEWARE = [
    "corsheaders.middleware.CorsMiddleware",  # must stay at the top
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

# --- Database (MySQL) --------------------------------------------------------

# MySQL is the database of this project (database "university_lost_and_found",
# see the "database" folder). DB_ENGINE=sqlite is only a quick way to run the
# automated tests on a computer that has no MySQL server installed.
DB_ENGINE = os.getenv("DB_ENGINE", "mysql").strip().lower()

if DB_ENGINE == "sqlite":
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": BASE_DIR / "db.sqlite3",
        }
    }
elif DB_ENGINE == "mysql":
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.mysql",
            "NAME": os.getenv("DB_NAME", "university_lost_and_found"),
            "USER": os.getenv("DB_USER", "lostfound_user"),
            "PASSWORD": os.getenv("DB_PASSWORD", ""),
            "HOST": os.getenv("DB_HOST", "127.0.0.1"),
            "PORT": os.getenv("DB_PORT", "3306"),
            "OPTIONS": {
                "charset": "utf8mb4",
                # Strict mode: MySQL refuses wrong data instead of silently cutting it.
                # InnoDB: the storage engine that supports foreign keys and transactions.
                "init_command": (
                    "SET sql_mode='STRICT_TRANS_TABLES', default_storage_engine=INNODB"
                ),
            },
            # The temporary database that "manage.py test" creates.
            "TEST": {"CHARSET": "utf8mb4", "COLLATION": "utf8mb4_unicode_ci"},
        }
    }
else:
    raise ImproperlyConfigured("DB_ENGINE must be 'mysql' or 'sqlite'.")

# --- Users and passwords -----------------------------------------------------

AUTH_USER_MODEL = "accounts.User"

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# Only e-mail addresses ending with "@<this domain>" may register.
UNIVERSITY_EMAIL_DOMAIN = os.getenv("UNIVERSITY_EMAIL_DOMAIN", "student.uol.edu.pk")

# The password reset link in the e-mail opens this page of the React app:
#   <FRONTEND_URL>/reset-password?uid=...&token=...
FRONTEND_URL = os.getenv("FRONTEND_URL", "http://localhost:3000")
FRONTEND_RESET_PASSWORD_PATH = "/reset-password"

# How long a password reset link works, in seconds (default: 1 hour).
# A link also stops working as soon as it has been used once: the token is
# made from the current password hash, so changing the password invalidates it.
PASSWORD_RESET_TIMEOUT = int(os.getenv("PASSWORD_RESET_TIMEOUT", "3600"))

# "Continue with Google": the OAuth 2.0 Client ID (type "Web application") from
# Google Cloud Console. Empty = Google sign-in is switched off. It is not a secret,
# but it must be the same value as VITE_GOOGLE_CLIENT_ID in the frontend's .env.
GOOGLE_CLIENT_ID = os.getenv("GOOGLE_CLIENT_ID", "").strip()

# While running "manage.py test" use a fast password hasher, so the tests finish
# sooner. It is never used when the server runs.
if len(sys.argv) > 1 and sys.argv[1] == "test":
    PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]

# --- Django REST Framework ---------------------------------------------------

REST_FRAMEWORK = {
    # React sends:  Authorization: Token <key>
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework.authentication.TokenAuthentication",
    ],
    # Every endpoint needs a logged-in user unless a view says otherwise.
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.IsAuthenticated",
    ],
    "DEFAULT_RENDERER_CLASSES": [
        "rest_framework.renderers.JSONRenderer",
    ],
    # Long lists are sent in pages: ?page=2 (see PAGE_SIZE below).
    "DEFAULT_PAGINATION_CLASS": "config.pagination.StandardPagination",
}

# --- Limits ------------------------------------------------------------------

PAGE_SIZE = int(os.getenv("PAGE_SIZE", "10"))  # items per page
MAX_PHOTO_SIZE_MB = float(os.getenv("MAX_PHOTO_SIZE_MB", "5"))  # one photo
MAX_PHOTOS_PER_ITEM = int(os.getenv("MAX_PHOTOS_PER_ITEM", "5"))  # photos of one report

# --- CORS (lets the React app call this API from another address) ------------

# Both spellings of the local address are allowed, because the browser treats
# http://localhost:3000 and http://127.0.0.1:3000 as two different sites.
CORS_ALLOWED_ORIGINS = env_list(
    "CORS_ALLOWED_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000"
)

# --- Brute-force protection ----------------------------------------------------

# How often one IP address may call login / register / password endpoints.
# Format: <number>/<second|minute|hour|day>. Empty = no limit.
AUTH_THROTTLE_RATE = os.getenv("AUTH_THROTTLE_RATE", "20/minute").strip()
if len(sys.argv) > 1 and sys.argv[1] == "test":
    AUTH_THROTTLE_RATE = ""  # tests that need the limit switch it on themselves

# --- HTTPS (only when the site is published on a real server) -----------------

# Set USE_HTTPS=True in .env once the site runs behind HTTPS. Then cookies are
# only sent over HTTPS, plain HTTP is redirected, and browsers are told to
# always use HTTPS. Leave it False on your own computer.
USE_HTTPS = env_bool("USE_HTTPS", False)
if USE_HTTPS:
    SECURE_SSL_REDIRECT = True
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_HSTS_SECONDS = 60 * 60 * 24 * 30
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_REFERRER_POLICY = "same-origin"
X_FRAME_OPTIONS = "DENY"

# --- E-mail ------------------------------------------------------------------

EMAIL_BACKEND = os.getenv(
    "EMAIL_BACKEND", "django.core.mail.backends.smtp.EmailBackend"
)
EMAIL_HOST = os.getenv("EMAIL_HOST", "smtp.gmail.com")
EMAIL_PORT = int(os.getenv("EMAIL_PORT", "587"))
EMAIL_USE_TLS = env_bool("EMAIL_USE_TLS", True)
EMAIL_HOST_USER = os.getenv("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = os.getenv("EMAIL_HOST_PASSWORD", "")
DEFAULT_FROM_EMAIL = os.getenv("DEFAULT_FROM_EMAIL", EMAIL_HOST_USER or "webmaster@localhost")
# Give up on a mail server that does not answer, so an admin's click
# ("Mark as Found", "Retry Email") gets an answer instead of waiting forever.
EMAIL_TIMEOUT = int(os.getenv("EMAIL_TIMEOUT", "20"))

# --- Language, time, files ---------------------------------------------------

LANGUAGE_CODE = "en-us"
TIME_ZONE = "Asia/Karachi"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"

# Uploaded photos are saved in the "media" folder.
MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
