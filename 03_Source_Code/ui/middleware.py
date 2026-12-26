from . import constants as C
from .services import get_backend


class CurrentUserMiddleware:
    """Puts the logged-in user (dict) on request.ui_user, or None.

    Must come after SessionMiddleware. A user that no longer exists (deleted
    while logged in) is logged out instead of crashing a page.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        request.ui_user = None
        user_id = request.session.get(C.SESSION_KEY)
        if user_id is not None:
            user = get_backend().get_user(user_id)
            if user is None:
                request.session.flush()
            else:
                request.ui_user = user
        return self.get_response(request)
