from .models import get_role


def role(request):
    """Make the current user's role available in every template as {{ user_role }}."""
    return {"user_role": get_role(request.user) if hasattr(request, "user") else None}
