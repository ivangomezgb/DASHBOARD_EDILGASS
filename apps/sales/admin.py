from django.contrib import admin

from apps.sales.models import Sale, SaleItem


class SaleItemInline(admin.TabularInline):
    model = SaleItem
    extra = 0
    readonly_fields = ("line_total",)


@admin.register(Sale)
class SaleAdmin(admin.ModelAdmin):
    list_display = ("invoice_number", "customer", "seller", "payment_method", "status", "total", "created_at")
    list_filter = ("status", "payment_method", "created_at")
    search_fields = ("invoice_number", "customer__full_name", "seller__full_name")
    inlines = [SaleItemInline]
