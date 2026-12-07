from django.urls import re_path

from apps.sales.views import SaleDetailView, SaleListCreateView, SaleStatusView

urlpatterns = [
    re_path(r"^$", SaleListCreateView.as_view(), name="sales-list"),
    re_path(r"^(?P<sale_id>\d+)/?$", SaleDetailView.as_view(), name="sales-detail"),
    re_path(r"^(?P<sale_id>\d+)/status/?$", SaleStatusView.as_view(), name="sales-status"),
]
