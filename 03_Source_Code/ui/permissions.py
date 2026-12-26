"""Server-side access control. Hiding a menu item is never the only protection."""
from functools import wraps
from urllib.parse import urlencode

from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect
from django.urls import reverse


def to_login(request):
    query = urlencode({"next": request.get_full_path()})
    return redirect(f"{reverse('ui:login')}?{query}")


def gate(request, roles=None):
    """Return a redirect response if not logged in, raise 403 if the role is not allowed, else None."""
    if request.ui_user is None:
        return to_login(request)
    if roles is not None and request.ui_user["role"] not in roles:
        raise PermissionDenied
    return None


def login_required(view):
    @wraps(view)
    def wrapper(request, *args, **kwargs):
        return gate(request) or view(request, *args, **kwargs)
    return wrapper


def roles_required(*roles):
    def decorator(view):
        @wraps(view)
        def wrapper(request, *args, **kwargs):
            return gate(request, roles) or view(request, *args, **kwargs)
        return wrapper
    return decorator
