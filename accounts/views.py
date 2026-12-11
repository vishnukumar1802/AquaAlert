from django.contrib import messages
from django.contrib.auth import logout
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect

from .models import Role, get_role

HOME_BY_ROLE = {
    Role.ADMIN: "admin_dashboard",
    Role.HEALTH_WORKER: "worker_dashboard",
    Role.HEALTH_OFFICER: "officer_dashboard",
    Role.WATER_TESTER: "tester_dashboard",
}


def csrf_failure(request, reason=""):
    """
    Shown instead of Django's plain "403 Forbidden" page when a form's security token is out of date
    (for example a form sent twice, or a page left open from before a login/logout).
    """
    if request.user.is_authenticated:
        # Usually a duplicate login submit: the first one already logged the user in.
        if request.path != "/login/":
            messages.warning(request, "That page was out of date, so nothing was saved. Please try again.")
        return redirect("home")
    messages.warning(request, "The page was out of date. Please log in again.")
    return redirect("login")


@login_required
def home(request):
    """After login, send each user to the dashboard for their role."""
    target = HOME_BY_ROLE.get(get_role(request.user))
    if target is None:
        logout(request)
        messages.error(request, "This account has no AquaAlert role. Ask the admin to assign one.")
        return redirect("login")
    return redirect(target)
