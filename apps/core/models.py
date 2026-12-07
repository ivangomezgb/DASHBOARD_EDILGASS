from django.conf import settings
from django.db import models
from django.utils import timezone


def format_dt(dt) -> str:
    """Format a datetime in local timezone as YYYY-MM-DD HH:MM:SS."""
    if dt is None:
        return ""
    if timezone.is_aware(dt):
        dt = timezone.localtime(dt)
    return dt.strftime("%Y-%m-%d %H:%M:%S")


class TimeStampedModel(models.Model):
    """Abstract base model with editable created_at and automatic updated_at."""

    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class ActivityLog(models.Model):
    """Audit trail for actions across EDILGASS modules."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="activity_logs",
    )
    action = models.CharField(max_length=100)
    detail = models.TextField()
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-created_at", "-id"]
        verbose_name = "Registro de actividad"
        verbose_name_plural = "Registros de actividad"

    def __str__(self) -> str:
        return f"{self.action} ({format_dt(self.created_at)})"


def log_activity(user, action: str, detail: str) -> None:
    """Create an ActivityLog entry safely."""
    actor = user if (user is not None and getattr(user, "is_authenticated", False)) else None
    ActivityLog.objects.create(user=actor, action=action, detail=detail)
