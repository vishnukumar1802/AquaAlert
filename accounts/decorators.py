from functools import wraps

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect

from .models import get_role


def role_required(*roles):
    """Allow a view only for logged-in users whose role is in `roles`."""

    def decorator(view):
        @wraps(view)
        @login_required
        def wrapper(request, *args, **kwargs):
            if get_role(request.user) not in roles:
                messages.error(request, "You do not have permission to open that page.")
                return redirect("home")
            return view(request, *args, **kwargs)

        return wrapper

    return decorator
