from django.conf import settings
from django.http import HttpResponse
from django.views import View
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView


class HealthCheckView(APIView):
    """Public health check endpoint."""

    permission_classes = [AllowAny]

    def get(self, request):
        return Response({"status": "ok", "app": "EDILGASS", "framework": "Django"})


class FrontendAppView(View):
    """Serve the EDILGASS single-page application."""

    def get(self, request):
        index_path = settings.BASE_DIR / "static" / "index.html"
        return HttpResponse(index_path.read_text(encoding="utf-8"), content_type="text/html; charset=utf-8")
