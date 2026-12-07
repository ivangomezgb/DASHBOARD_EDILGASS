from django.urls import include, path, re_path

from apps.core.views import HealthCheckView

# Central API router: add new modular apps here
urlpatterns = [
    re_path(r"^health/?$", HealthCheckView.as_view(), name="api-health"),
    path("auth/", include("apps.accounts.auth_urls")),
    path("users", include("apps.accounts.users_urls")),
    path("users/", include("apps.accounts.users_urls")),
    path("customers", include("apps.customers.urls")),
    path("customers/", include("apps.customers.urls")),
    path("products", include("apps.inventory.urls")),
    path("products/", include("apps.inventory.urls")),
    path("sales", include("apps.sales.urls")),
    path("sales/", include("apps.sales.urls")),
    path("", include("apps.reports.urls")),
    path("accessibility/", include("apps.accessibility.urls")),
]
