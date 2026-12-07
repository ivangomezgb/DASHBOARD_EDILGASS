from datetime import datetime
from math import ceil

from django.db.models import Count, FloatField, Q, Sum, Value
from django.db.models.functions import Coalesce
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.models import format_dt
from apps.core.permissions import IsAdminRole
from apps.sales import services
from apps.sales.models import Sale
from apps.sales.serializers import (
    SaleCreateSerializer,
    SaleStatusUpdateSerializer,
    serialize_sale_detail,
)


def _parse_date(date_str: str, end_of_day: bool = False):
    try:
        dt = datetime.strptime(date_str.strip(), "%Y-%m-%d")
        if end_of_day:
            dt = dt.replace(hour=23, minute=59, second=59, microsecond=999999)
        else:
            dt = dt.replace(hour=0, minute=0, second=0, microsecond=0)
        return timezone.make_aware(dt, timezone.get_current_timezone())
    except ValueError:
        return None


class SaleListCreateView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        search = (request.query_params.get("search") or "").strip()
        status_filter = request.query_params.get("status")
        payment_method = request.query_params.get("payment_method")
        date_from = request.query_params.get("date_from")
        date_to = request.query_params.get("date_to")

        try:
            page = max(1, int(request.query_params.get("page", 1)))
        except ValueError:
            page = 1
        try:
            page_size = min(100, max(1, int(request.query_params.get("page_size", 12))))
        except ValueError:
            page_size = 12

        qs = Sale.objects.select_related("customer", "seller").all()
        if search:
            qs = qs.filter(
                Q(invoice_number__icontains=search)
                | Q(customer__full_name__icontains=search)
                | Q(seller__full_name__icontains=search)
            )
        if status_filter and status_filter != "Todos":
            qs = qs.filter(status=status_filter)
        if payment_method and payment_method != "Todos":
            qs = qs.filter(payment_method=payment_method)
        if date_from:
            dt_from = _parse_date(date_from, end_of_day=False)
            if dt_from:
                qs = qs.filter(created_at__gte=dt_from)
        if date_to:
            dt_to = _parse_date(date_to, end_of_day=True)
            if dt_to:
                qs = qs.filter(created_at__lte=dt_to)

        agg = qs.aggregate(
            total_amount=Coalesce(Sum("total", filter=~Q(status="Cancelada")), Value(0.0), output_field=FloatField()),
            completed_count=Count("id", filter=Q(status="Completada")),
            pending_count=Count("id", filter=Q(status="Pendiente")),
            in_route_count=Count("id", filter=Q(status="En Ruta")),
            cancelled_count=Count("id", filter=Q(status="Cancelada")),
        )

        total = qs.count()
        total_pages = max(1, ceil(total / page_size))
        offset = (page - 1) * page_size

        page_qs = (
            qs.annotate(items_count=Coalesce(Sum("items__quantity"), Value(0)))
            .order_by("-created_at", "-id")[offset : offset + page_size]
        )

        items = [
            {
                "id": s.id,
                "invoice_number": s.invoice_number,
                "subtotal": s.subtotal,
                "tax": s.tax,
                "total": s.total,
                "payment_method": s.payment_method,
                "status": s.status,
                "delivery_address": s.delivery_address or s.customer.address,
                "created_at": format_dt(s.created_at),
                "customer_id": s.customer_id,
                "customer_name": s.customer.full_name,
                "customer_zone": s.customer.zone,
                "seller_name": s.seller.full_name,
                "items_count": int(s.items_count or 0),
            }
            for s in page_qs
        ]

        return Response(
            {
                "items": items,
                "total": total,
                "page": page,
                "page_size": page_size,
                "total_pages": total_pages,
                "summary": {
                    "total_amount": round(float(agg["total_amount"] or 0.0), 2),
                    "completed_count": int(agg["completed_count"] or 0),
                    "pending_count": int(agg["pending_count"] or 0),
                    "in_route_count": int(agg["in_route_count"] or 0),
                    "cancelled_count": int(agg["cancelled_count"] or 0),
                },
            }
        )

    def post(self, request):
        serializer = SaleCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        sale = services.create_sale(request.user, serializer.validated_data)
        return Response(serialize_sale_detail(sale), status=status.HTTP_201_CREATED)


class SaleDetailView(APIView):
    def get_permissions(self):
        if self.request.method == "DELETE":
            return [IsAdminRole()]
        return [IsAuthenticated()]

    def get(self, request, sale_id: int):
        sale = get_object_or_404(Sale.objects.select_related("customer", "seller"), pk=sale_id)
        return Response(serialize_sale_detail(sale))

    def delete(self, request, sale_id: int):
        sale = get_object_or_404(Sale, pk=sale_id)
        invoice = services.delete_sale(request.user, sale)
        return Response({"message": f"Venta {invoice} eliminada."})


class SaleStatusView(APIView):
    permission_classes = [IsAuthenticated]

    def patch(self, request, sale_id: int):
        sale = get_object_or_404(Sale.objects.select_related("customer", "seller"), pk=sale_id)
        serializer = SaleStatusUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        updated = services.update_sale_status(request.user, sale, serializer.validated_data["status"])
        return Response(serialize_sale_detail(updated))
