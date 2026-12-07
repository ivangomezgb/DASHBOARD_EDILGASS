from django.conf import settings
from django.db import models


class UserAccessibilityPrefs(models.Model):
    """Persisted WCAG 2.1 accessibility preferences per user."""

    COLOR_BLIND_CHOICES = [
        ("none", "Ninguno"),
        ("protanopia", "Protanopía"),
        ("deuteranopia", "Deuteranopía"),
        ("tritanopia", "Tritanopía"),
        ("grayscale", "Escala de grises"),
    ]
    LINE_SPACING_CHOICES = [
        ("normal", "Normal"),
        ("comfortable", "Cómodo"),
        ("wide", "Amplio"),
    ]

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        primary_key=True,
        related_name="accessibility_prefs",
    )
    font_scale = models.IntegerField(default=100)
    high_contrast = models.BooleanField(default=False)
    dyslexia_font = models.BooleanField(default=False)
    reduced_motion = models.BooleanField(default=False)
    color_blind_mode = models.CharField(max_length=20, choices=COLOR_BLIND_CHOICES, default="none")
    focus_highlight = models.BooleanField(default=True)
    line_spacing = models.CharField(max_length=20, choices=LINE_SPACING_CHOICES, default="normal")
    screen_reader_announcements = models.BooleanField(default=True)
    voice_reading = models.BooleanField(default=False)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Preferencias de Accesibilidad"
        verbose_name_plural = "Preferencias de Accesibilidad"

    def __str__(self) -> str:
        return f"Accesibilidad — {self.user}"
