from django.contrib import admin

from apps.core.models import ActivityLog


@admin.register(ActivityLog)
class ActivityLogAdmin(admin.ModelAdmin):
    list_display = ("id", "action", "user", "created_at")
    list_filter = ("action", "created_at")
    search_fields = ("action", "detail", "user__full_name", "user__email")
    readonly_fields = ("created_at",)
