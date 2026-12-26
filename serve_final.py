"""Local-only WSGI origin for an approved reverse proxy / tunnel deployment."""
import os

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

from django.conf import settings
from config.wsgi import application
from waitress import serve
from whitenoise import WhiteNoise

if settings.DEBUG or not settings.SESSION_COOKIE_SECURE:
    raise RuntimeError("Set DEBUG=False and HTTPS=True before running the deployment origin.")
if not settings.STATIC_ROOT.is_dir():
    raise RuntimeError("Run manage.py collectstatic --noinput first.")

application = WhiteNoise(application, root=str(settings.STATIC_ROOT), prefix="static/")
# Only localhost can connect to the origin. Trust only the local reverse proxy.
serve(application, host="127.0.0.1", port=8000,
      trusted_proxy="127.0.0.1", trusted_proxy_headers={"x-forwarded-proto"})
