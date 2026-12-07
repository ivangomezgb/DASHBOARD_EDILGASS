from datetime import timedelta

from django.db.models import Count, FloatField, Max, Q, Sum, Value
from django.db.models.functions import Coalesce
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.models import format_dt, log_activity
from apps.core.permissions import IsAdminRole
from apps.customers.models import Customer
from apps.customers.serializers import (
    CustomerCreateSerializer,
    CustomerSerializer,
    CustomerUpdateSerializer,
)


class CustomerListCreateView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        search = (request.query_params.get("search") or "").strip()
        customer_type = request.query_params.get("customer_type")
        status_filter = request.query_params.get("status")
        only_new_days = request.query_params.get("only_new_days")
        priority_only = (request.query_params.get("priority_only") or "").lower() in ("1", "true", "yes")

        now = timezone.now()
        cutoff_7d = now - timedelta(days=7)
        cutoff_30d = now - timedelta(days=30)

        qs = Customer.objects.all()
        if search:
            qs = qs.filter(
                Q(full_name__icontains=search)
                | Q(email__icontains=search)
                | Q(phone__icontains=search)
                | Q(zone__icontains=search)
            )
        if customer_type and customer_type != "Todos":
            qs = qs.filter(customer_type=customer_type)
        if status_filter and status_filter != "Todos":
            qs = qs.filter(status=status_filter)
        if only_new_days:
            try:
                days_int = max(1, min(365, int(only_new_days)))
                cutoff_custom = (now - timedelta(days=days_int)).replace(hour=0, minute=0, second=0, microsecond=0)
                qs = qs.filter(created_at__gte=cutoff_custom)
            except ValueError:
                pass
        if priority_only:
            qs = qs.filter(Q(priority_delivery=True) | ~Q(accessibility_needs="Ninguna"))

        non_cancelled = ~Q(sales__status="Cancelada")
        qs = qs.annotate(
            sales_count=Count("sales", filter=non_cancelled),
            total_spent=Coalesce(
                Sum("sales__total", filter=non_cancelled),
                Value(0.0),
                output_field=FloatField(),
            ),
            last_purchase_at=Max("sales__created_at"),
        ).order_by("-created_at", "-id")

        items = []
        for c in qs:
            items.append(
                {
                    "id": c.id,
                    "full_name": c.full_name,
                    "email": c.email,
                    "phone": c.phone,
                    "address": c.address,
                    "zone": c.zone,
                    "customer_type": c.customer_type,
                    "status": c.status,
                    "accessibility_needs": c.accessibility_needs,
                    "preferred_contact": c.preferred_contact,
                    "priority_delivery": bool(c.priority_delivery),
                    "created_at": format_dt(c.created_at),
                    "sales_count": int(c.sales_count or 0),
                    "total_spent": round(float(c.total_spent or 0.0), 2),
                    "last_purchase_at": format_dt(c.last_purchase_at) if c.last_purchase_at else None,
                    "is_new_7d": c.created_at >= cutoff_7d.replace(hour=0, minute=0, second=0, microsecond=0),
                }
            )

        kpis = {
            "total_customers": Customer.objects.count(),
            "new_7d": Customer.objects.filter(
                created_at__gte=cutoff_7d.replace(hour=0, minute=0, second=0, microsecond=0)
            ).count(),
            "new_30d": Customer.objects.filter(
                created_at__gte=cutoff_30d.replace(hour=0, minute=0, second=0, microsecond=0)
            ).count(),
            "active_customers": Customer.objects.filter(status="Activo").count(),
        }
        return Response({"items": items, "kpis": kpis})

    def post(self, request):
        serializer = CustomerCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        if Customer.objects.filter(email=data["email"]).exists():
            return Response(
                {"detail": "Ya existe un cliente registrado con ese correo."},
                status=status.HTTP_409_CONFLICT,
            )

        customer = Customer.objects.create(
            full_name=data["full_name"].strip(),
            email=data["email"],
            phone=data["phone"].strip(),
            address=data["address"].strip(),
            zone=data.get("zone", "Centro").strip(),
            customer_type=data.get("customer_type", "Residencial"),
            status=data.get("status", "Activo"),
            accessibility_needs=(data.get("accessibility_needs") or "Ninguna").strip(),
            preferred_contact=(data.get("preferred_contact") or "Teléfono").strip(),
            priority_delivery=bool(data.get("priority_delivery", False)),
        )
        log_activity(request.user, "Nuevo cliente", f"Cliente {customer.full_name} creado.")
        return Response({"customer": CustomerSerializer(customer).data}, status=status.HTTP_201_CREATED)


class CustomerDetailView(APIView):
    def get_permissions(self):
        if self.request.method == "DELETE":
            return [IsAdminRole()]
        return [IsAuthenticated()]

    def put(self, request, customer_id: int):
        customer = get_object_or_404(Customer, pk=customer_id)
        serializer = CustomerUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        new_email = data.get("email")
        if new_email and new_email != customer.email:
            if Customer.objects.filter(email=new_email).exclude(pk=customer_id).exists():
                return Response(
                    {"detail": "Ese correo electrónico ya pertenece a otro cliente."},
                    status=status.HTTP_409_CONFLICT,
                )

        if "full_name" in data:
            customer.full_name = data["full_name"].strip()
        if "email" in data:
            customer.email = data["email"]
        if "phone" in data:
            customer.phone = data["phone"].strip()
        if "address" in data:
            customer.address = data["address"].strip()
        if "zone" in data:
            customer.zone = data["zone"].strip()
        if "customer_type" in data:
            customer.customer_type = data["customer_type"]
        if "status" in data:
            customer.status = data["status"]
        if "accessibility_needs" in data:
            customer.accessibility_needs = (data["accessibility_needs"] or "Ninguna").strip()
        if "preferred_contact" in data:
            customer.preferred_contact = (data["preferred_contact"] or "Teléfono").strip()
        if "priority_delivery" in data:
            customer.priority_delivery = bool(data["priority_delivery"])

        customer.save()
        log_activity(request.user, "Cliente actualizado", f"Datos de {customer.full_name} actualizados.")
        return Response({"customer": CustomerSerializer(customer).data})

    def delete(self, request, customer_id: int):
        customer = get_object_or_404(Customer, pk=customer_id)
        if customer.sales.exists():
            return Response(
                {"detail": "No se puede eliminar un cliente con historial de ventas. Márcalo como Inactivo."},
                status=status.HTTP_409_CONFLICT,
            )
        name = customer.full_name
        customer.delete()
        log_activity(request.user, "Cliente eliminado", f"Cliente {name} eliminado.")
        return Response({"message": "Cliente eliminado correctamente."})
