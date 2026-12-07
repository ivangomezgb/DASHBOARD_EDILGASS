from django.urls import re_path

from apps.inventory.views import ProductDetailView, ProductListCreateView, ProductStockAdjustView

urlpatterns = [
    re_path(r"^$", ProductListCreateView.as_view(), name="products-list"),
    re_path(r"^(?P<product_id>\d+)/?$", ProductDetailView.as_view(), name="products-detail"),
    re_path(r"^(?P<product_id>\d+)/stock/?$", ProductStockAdjustView.as_view(), name="products-stock"),
]
