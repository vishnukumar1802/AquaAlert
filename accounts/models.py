from django.conf import settings
from django.db import models


class Role(models.TextChoices):
    ADMIN = "admin", "Admin"
    HEALTH_WORKER = "worker", "Health Worker"
    HEALTH_OFFICER = "officer", "Health Officer"
    WATER_TESTER = "tester", "Water Testing Officer"


class Profile(models.Model):
    """Extra details for each login: which role it has and (for health workers) which village."""

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="profile")
    role = models.CharField(max_length=20, choices=Role.choices, default=Role.HEALTH_WORKER)
    village = models.ForeignKey(
        "surveillance.Village",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        help_text="Required for health workers: they report cases for this village only.",
    )
    phone = models.CharField(max_length=15, blank=True)

    def __str__(self):
        return f"{self.user.get_full_name() or self.user.username} ({self.get_role_display()})"


def get_role(user):
    """Return the role code of a user ('admin', 'worker', 'officer', 'tester') or None."""
    if not user.is_authenticated:
        return None
    profile = getattr(user, "profile", None)
    if profile:
        return profile.role
    return Role.ADMIN if user.is_superuser else None
