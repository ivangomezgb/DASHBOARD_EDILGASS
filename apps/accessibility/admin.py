from django.contrib import admin

from apps.accessibility.models import UserAccessibilityPrefs


@admin.register(UserAccessibilityPrefs)
class UserAccessibilityPrefsAdmin(admin.ModelAdmin):
    list_display = (
        "user",
        "font_scale",
        "high_contrast",
        "dyslexia_font",
        "color_blind_mode",
        "reduced_motion",
        "updated_at",
    )
    list_filter = ("high_contrast", "dyslexia_font", "color_blind_mode", "reduced_motion")
