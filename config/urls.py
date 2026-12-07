from django.contrib import admin
from django.urls import include, path

from apps.core.views import FrontendAppView

admin.site.site_header = "EDILGASS — Administración"
admin.site.site_title = "EDILGASS Admin"
admin.site.index_title = "Panel de Control Django"

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/", include("apps.core.api_urls")),
    path("", FrontendAppView.as_view(), name="frontend"),
]
