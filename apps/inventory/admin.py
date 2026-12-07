from django.contrib import admin

from apps.inventory.models import Product


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ("sku", "name", "category", "unit_price", "stock", "min_stock", "is_active")
    list_filter = ("category", "is_active")
    search_fields = ("sku", "name", "description")
