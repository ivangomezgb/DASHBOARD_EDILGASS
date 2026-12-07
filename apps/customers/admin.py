from django.contrib import admin

from apps.customers.models import Customer


@admin.register(Customer)
class CustomerAdmin(admin.ModelAdmin):
    list_display = (
        "full_name",
        "zone",
        "customer_type",
        "priority_delivery",
        "accessibility_needs",
        "status",
        "created_at",
    )
    list_filter = ("zone", "customer_type", "status", "priority_delivery", "accessibility_needs")
    search_fields = ("full_name", "email", "phone", "address")
