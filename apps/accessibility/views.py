from django.db.models import Count, Q
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accessibility.models import UserAccessibilityPrefs
from apps.accessibility.serializers import AccessibilityPrefsSerializer
from apps.core.models import format_dt, log_activity
from apps.customers.models import Customer
from apps.sales.models import Sale

DEFAULT_PREFS = {
    "font_scale": 100,
    "high_contrast": False,
    "dyslexia_font": False,
    "reduced_motion": False,
    "color_blind_mode": "none",
    "focus_highlight": True,
    "line_spacing": "normal",
    "screen_reader_announcements": True,
    "voice_reading": False,
}

WCAG_CHECKLIST = [
    {
        "criterion": "Contraste Alto WCAG AAA",
        "code": "1.4.6",
        "description": "Paleta de alto contraste y bordes reforzados para baja visión.",
        "status": "Activo",
    },
    {
        "criterion": "Escalado Tipográfico 90%–140%",
        "code": "1.4.4",
        "description": "Redimensionamiento fluido sin pérdida de contenido ni superposición.",
        "status": "Activo",
    },
    {
        "criterion": "Filtros para Daltonismo",
        "code": "1.4.1",
        "description": "Modos Protanopía, Deuteranopía, Tritanopía y escala de grises.",
        "status": "Activo",
    },
    {
        "criterion": "Tipografía Lectura Fácil / Dislexia",
        "code": "1.4.12",
        "description": "Espaciado ampliado entre letras, palabras y líneas para lectura cómoda.",
        "status": "Activo",
    },
    {
        "criterion": "Reducción de Movimiento",
        "code": "2.3.3",
        "description": "Desactivación inmediata de transiciones y animaciones visuales.",
        "status": "Activo",
    },
    {
        "criterion": "Navegación Completa por Teclado y Skip Link",
        "code": "2.1.1 / 2.4.1",
        "description": "Atajos Alt+1..6, Alt+A, foco visible reforzado y salto al contenido principal.",
        "status": "Activo",
    },
    {
        "criterion": "Anuncios ARIA Live para Lectores",
        "code": "4.1.3",
        "description": "Región aria-live para anunciar cambios de vista y acciones clave.",
        "status": "Activo",
    },
    {
        "criterion": "Lectura en Voz Alta (Web Speech API)",
        "code": "Asistencia",
        "description": "Síntesis de voz en español para resúmenes, KPIs y notificaciones.",
        "status": "Activo",
    },
]


def _prefs_to_dict(obj: UserAccessibilityPrefs | None) -> dict:
    if obj is None:
        return dict(DEFAULT_PREFS)
    return {
        "font_scale": int(obj.font_scale),
        "high_contrast": bool(obj.high_contrast),
        "dyslexia_font": bool(obj.dyslexia_font),
        "reduced_motion": bool(obj.reduced_motion),
        "color_blind_mode": obj.color_blind_mode,
        "focus_highlight": bool(obj.focus_highlight),
        "line_spacing": obj.line_spacing,
        "screen_reader_announcements": bool(obj.screen_reader_announcements),
        "voice_reading": bool(obj.voice_reading),
    }


class AccessibilityPreferencesView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        prefs = UserAccessibilityPrefs.objects.filter(user=request.user).first()
        return Response({"preferences": _prefs_to_dict(prefs)})

    def put(self, request):
        serializer = AccessibilityPrefsSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        prefs, _ = UserAccessibilityPrefs.objects.update_or_create(
            user=request.user,
            defaults=serializer.validated_data,
        )
        log_activity(
            request.user,
            "Accesibilidad",
            f"Preferencias de accesibilidad actualizadas por {request.user.full_name}.",
        )
        return Response({"preferences": _prefs_to_dict(prefs)})


class AccessibilityPreferencesResetView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        UserAccessibilityPrefs.objects.update_or_create(
            user=request.user,
            defaults=dict(DEFAULT_PREFS),
        )
        return Response({"preferences": dict(DEFAULT_PREFS)})


class InclusionSummaryView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        total_customers = Customer.objects.count()
        priority_qs = Customer.objects.filter(
            Q(priority_delivery=True) | ~Q(accessibility_needs="Ninguna")
        ).order_by("-priority_delivery", "full_name")

        priority_customers_list = [
            {
                "id": c.id,
                "full_name": c.full_name,
                "email": c.email,
                "phone": c.phone,
                "address": c.address,
                "zone": c.zone,
                "customer_type": c.customer_type,
                "accessibility_needs": c.accessibility_needs,
                "preferred_contact": c.preferred_contact,
                "priority_delivery": bool(c.priority_delivery),
                "status": c.status,
            }
            for c in priority_qs
        ]

        needs_breakdown = [
            {"need": r["accessibility_needs"], "count": int(r["count"])}
            for r in Customer.objects.exclude(accessibility_needs="Ninguna")
            .values("accessibility_needs")
            .annotate(count=Count("id"))
            .order_by("-count")
        ]

        contact_breakdown = [
            {"channel": r["preferred_contact"], "count": int(r["count"])}
            for r in Customer.objects.values("preferred_contact")
            .annotate(count=Count("id"))
            .order_by("-count")
        ]

        active_priority_sales = [
            {
                "id": s.id,
                "invoice_number": s.invoice_number,
                "total": s.total,
                "status": s.status,
                "created_at": format_dt(s.created_at),
                "customer_name": s.customer.full_name,
                "customer_zone": s.customer.zone,
                "accessibility_needs": s.customer.accessibility_needs,
                "preferred_contact": s.customer.preferred_contact,
            }
            for s in Sale.objects.select_related("customer")
            .filter(customer__priority_delivery=True, status__in=["Pendiente", "En Ruta"])
            .order_by("-created_at")
        ]

        priority_count = len(priority_customers_list)
        inclusion_pct = round((priority_count / total_customers) * 100.0, 1) if total_customers > 0 else 0.0

        return Response(
            {
                "kpis": {
                    "priority_customers": priority_count,
                    "total_customers": total_customers,
                    "inclusion_pct": inclusion_pct,
                    "active_priority_orders": len(active_priority_sales),
                    "accessible_channels_count": len(contact_breakdown),
                },
                "needs_breakdown": needs_breakdown,
                "contact_breakdown": contact_breakdown,
                "priority_customers_list": priority_customers_list,
                "active_priority_sales": active_priority_sales,
                "wcag_checklist": WCAG_CHECKLIST,
            }
        )
