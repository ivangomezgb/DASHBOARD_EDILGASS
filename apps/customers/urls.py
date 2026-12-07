from django.urls import re_path

from apps.customers.views import CustomerDetailView, CustomerListCreateView

urlpatterns = [
    re_path(r"^$", CustomerListCreateView.as_view(), name="customers-list"),
    re_path(r"^(?P<customer_id>\d+)/?$", CustomerDetailView.as_view(), name="customers-detail"),
]
