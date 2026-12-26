"""
Frontend demo settings (FE Week 2).

This standalone project exists so the UI can be run and tested on its own.
When merging into the team project, copy the `ui/` app and add the three
items marked "UI APP" below to the team's real settings.py. Real secrets
come from the environment / .env (never committed).
"""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "dev-only-insecure-key-change-me")
DEBUG = os.environ.get("DJANGO_DEBUG", "1") == "1"
ALLOWED_HOSTS = os.environ.get("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1").split(",")

INSTALLED_APPS = [
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "ui",  # UI APP (1/3)
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "ui.middleware.CurrentUserMiddleware",  # UI APP (2/3)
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
                "django.contrib.messages.context_processors.messages",
                "ui.context_processors.ui_menu",  # UI APP (3/3)
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

# Mock mode needs no database. The real project keeps its own DATABASES
# (PostgreSQL); the SQL schema stays the single source of truth.
DATABASES = {}

# Mock login keeps only the user id in a signed cookie: no Django auth tables,
# no second user table.
SESSION_ENGINE = "django.contrib.sessions.backends.signed_cookies"
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_FAILURE_VIEW = "ui.views.csrf_failure"

# Data layer used by every screen. Switch to the real backend adapter
# (see ui/services.py, class DjangoBackend) when BE views are ready (FE-05).
UI_DATA_BACKEND = os.environ.get("UI_DATA_BACKEND", "ui.services.MockBackend")

LANGUAGE_CODE = "en-us"
TIME_ZONE = "Europe/Istanbul"
USE_I18N = False
USE_TZ = True

STATIC_URL = "static/"
