"""Settings for the local preview only. Do not use them for the real project."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

SECRET_KEY = "preview-only-not-secret"
DEBUG = True
ALLOWED_HOSTS = ["127.0.0.1", "localhost"]
ROOT_URLCONF = "preview_site.urls"
DATABASES = {}
USE_TZ = False  # the schema uses "timestamp without time zone"
LANGUAGE_CODE = "en"

INSTALLED_APPS = ["django.contrib.messages", "django.contrib.staticfiles"]
MIDDLEWARE = [
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
]
SESSION_ENGINE = "django.contrib.sessions.backends.signed_cookies"
MESSAGE_STORAGE = "django.contrib.messages.storage.cookie.CookieStorage"

TEMPLATES = [{
    "BACKEND": "django.template.backends.django.DjangoTemplates",
    "DIRS": [ROOT / "templates"],
    "OPTIONS": {"context_processors": [
        "django.template.context_processors.request",
        "django.contrib.messages.context_processors.messages",
        "preview_site.views.current_user_context",
    ]},
}]

STATIC_URL = "/static/"
STATICFILES_DIRS = [ROOT / "static"]
