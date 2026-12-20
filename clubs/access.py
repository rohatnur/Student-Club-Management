"""Small login and permission layer, using the project's own users table."""
from functools import wraps

from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect
from django.utils.crypto import constant_time_compare, salted_hmac

from .models import Membership, User


def session_signature(user):
    return salted_hmac("student-club-login", user.password_hash, algorithm="sha256").hexdigest()


def start_session(request, user):
    request.session.flush()
    request.session["user_id"] = user.pk
    request.session["auth_signature"] = session_signature(user)


class CurrentUserMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        request.current_user = None
        user_id = request.session.get("user_id")
        if user_id is not None:
            user = User.objects.filter(pk=user_id).first()
            signature = request.session.get("auth_signature", "")
            if user and constant_time_compare(signature, session_signature(user)):
                request.current_user = user
            else:
                request.session.flush()
        return self.get_response(request)


def require_roles(*roles):
    def decorate(view):
        @wraps(view)
        def wrapped(request, *args, **kwargs):
            user = request.current_user
            if user is None:
                return redirect("login")
            if roles and user.role not in roles:
                raise PermissionDenied("You do not have permission for this action.")
            return view(request, *args, **kwargs)
        return wrapped
    return decorate


def assigned_club_ids(user):
    return Membership.objects.filter(
        user_id=user.pk, membership_role="officer", status="approved"
    ).values_list("club_id", flat=True)
