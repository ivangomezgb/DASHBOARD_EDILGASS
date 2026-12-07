import csv
import io
from datetime import timedelta

from django.db.models import Avg, Count, F, FloatField, Q, Sum, Value
from django.db.models.functions import Coalesce
from django.http import HttpResponse
from django.utils import timezone
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import User
from apps.core.models import ActivityLog, format_dt
from apps.customers.models import Customer
from apps.inventory.models import Product
from apps.sales.models import Sale, SaleItem

RANGE_DAYS = {
    "7d": 7,
    "30d": 30,
    "90d": 90,
    "12m": 365,
}

SPANISH_MONTHS = ["Ene", "Feb", "Mar", "Abr", "May", "Jun", "Jul", "Ago", "Sep", "Oct", "Nov", "Dic"]


def _pct_delta(current: float, previous: float) -> float:
    if previous == 0:
        return 100.0 if current > 0 else 0.0
    return round(((current - previous) / previous) * 100.0, 1)


def _get_range(request) -> tuple[str, int]:
    range_param = request.query_params.get("range", "30d")
    if range_param not in RANGE_DAYS:
        range_param = "30d"
    return range_param, RANGE_DAYS[range_param]


def _csv_response(filename: str, headers: list[str], rows: list[list]) -> HttpResponse:
    buf = io.StringIO()
    buf.write("\ufeff")
    writer = csv.writer(buf)
    writer.writerow(headers)
    writer.writerows(rows)
    response = HttpResponse(buf.getvalue(), content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    return response


class DashboardSummaryView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        range_param, days = _get_range(request)
        now = timezone.localtime(timezone.now())
        curr_start = (now - timedelta(days=days)).replace(hour=0, minute=0, second=0, microsecond=0)
        prev_start = (now - timedelta(days=days * 2)).replace(hour=0, minute=0, second=0, microsecond=0)
        now_end = now.replace(hour=23, minute=59, second=59, microsecond=999999)

        curr_sales_qs = Sale.objects.filter(created_at__gte=curr_start, created_at__lte=now_end)
        prev_sales_qs = Sale.objects.filter(created_at__gte=prev_start, created_at__lt=curr_start)

        curr_agg = curr_sales_qs.aggregate(
            total_sales=Count("id"),
            total_revenue=Coalesce(Sum("total", filter=~Q(status="Cancelada")), Value(0.0), output_field=FloatField()),
            completed_sales=Count("id", filter=Q(status="Completada")),
            active_sales=Count("id", filter=~Q(status="Cancelada")),
        )
        prev_agg = prev_sales_qs.aggregate(
            total_sales=Count("id"),
            total_revenue=Coalesce(Sum("total", filter=~Q(status="Cancelada")), Value(0.0), output_field=FloatField()),
            active_sales=Count("id", filter=~Q(status="Cancelada")),
        )

        curr_new_cust = Customer.objects.filter(created_at__gte=curr_start, created_at__lte=now_end).count()
        prev_new_cust = Customer.objects.filter(created_at__gte=prev_start, created_at__lt=curr_start).count()
        total_customers = Customer.objects.count()
        new_staff_users = User.objects.filter(created_at__gte=curr_start).count()

        low_stock_products = [
            {
                "id": p.id,
                "sku": p.sku,
                "name": p.name,
                "category": p.category,
                "stock": p.stock,
                "min_stock": p.min_stock,
                "unit_price": p.unit_price,
            }
            for p in Product.objects.filter(is_active=True)
            .filter(~Q(category="Servicios"), stock__lte=F("min_stock"))
            .order_by(F("stock") - F("min_stock"), "stock")
        ]

        pending_orders_count = Sale.objects.filter(status__in=["Pendiente", "En Ruta"]).count()

        curr_revenue = float(curr_agg["total_revenue"] or 0.0)
        prev_revenue = float(prev_agg["total_revenue"] or 0.0)
        curr_sales_count = int(curr_agg["total_sales"] or 0)
        prev_sales_count = int(prev_agg["total_sales"] or 0)
        curr_active_sales = int(curr_agg["active_sales"] or 0)
        prev_active_sales = int(prev_agg["active_sales"] or 0)

        curr_avg_ticket = round(curr_revenue / curr_active_sales, 2) if curr_active_sales > 0 else 0.0
        prev_avg_ticket = round(prev_revenue / prev_active_sales, 2) if prev_active_sales > 0 else 0.0

        # Build time series in Python from fetched rows (portable SQLite & PostgreSQL)
        series_rows = curr_sales_qs.values("created_at", "total", "status")
        sales_series = []
        if range_param == "12m":
            bucket_map: dict[str, list[float | int]] = {}
            for row in series_rows:
                dt = timezone.localtime(row["created_at"])
                key = dt.strftime("%Y-%m")
                rev, cnt = bucket_map.get(key, [0.0, 0])
                if row["status"] != "Cancelada":
                    rev += float(row["total"])
                cnt += 1
                bucket_map[key] = [rev, cnt]

            year, month = now.year, now.month
            months_list = []
            for _ in range(12):
                months_list.append((year, month))
                month -= 1
                if month == 0:
                    month = 12
                    year -= 1
            months_list.reverse()

            for y, m in months_list:
                key = f"{y:04d}-{m:02d}"
                rev, cnt = bucket_map.get(key, [0.0, 0])
                sales_series.append(
                    {
                        "label": f"{SPANISH_MONTHS[m - 1]} {str(y)[2:]}",
                        "date": key,
                        "revenue": round(float(rev), 2),
                        "count": int(cnt),
                    }
                )
        else:
            bucket_map = {}
            for row in series_rows:
                dt = timezone.localtime(row["created_at"])
                key = dt.strftime("%Y-%m-%d")
                rev, cnt = bucket_map.get(key, [0.0, 0])
                if row["status"] != "Cancelada":
                    rev += float(row["total"])
                cnt += 1
                bucket_map[key] = [rev, cnt]

            for offset in range(days - 1, -1, -1):
                day_dt = now - timedelta(days=offset)
                key = day_dt.strftime("%Y-%m-%d")
                rev, cnt = bucket_map.get(key, [0.0, 0])
                sales_series.append(
                    {
                        "label": day_dt.strftime("%d/%m"),
                        "date": key,
                        "revenue": round(float(rev), 2),
                        "count": int(cnt),
                    }
                )

        payment_breakdown = [
            {
                "method": r["payment_method"],
                "total": round(float(r["total"] or 0.0), 2),
                "count": int(r["count"] or 0),
            }
            for r in Sale.objects.filter(created_at__gte=curr_start)
            .exclude(status="Cancelada")
            .values("payment_method")
            .annotate(total=Coalesce(Sum("total"), Value(0.0), output_field=FloatField()), count=Count("id"))
            .order_by("-total")
        ]

        top_products = [
            {
                "name": r["product__name"],
                "sku": r["product__sku"],
                "category": r["product__category"],
                "quantity": int(r["quantity"] or 0),
                "revenue": round(float(r["revenue"] or 0.0), 2),
            }
            for r in SaleItem.objects.filter(sale__created_at__gte=curr_start)
            .exclude(sale__status="Cancelada")
            .values("product__id", "product__name", "product__sku", "product__category")
            .annotate(
                quantity=Coalesce(Sum("quantity"), Value(0)),
                revenue=Coalesce(Sum("line_total"), Value(0.0), output_field=FloatField()),
            )
            .order_by("-revenue")[:6]
        ]

        recent_sales = [
            {
                "id": s.id,
                "invoice_number": s.invoice_number,
                "total": s.total,
                "payment_method": s.payment_method,
                "status": s.status,
                "created_at": format_dt(s.created_at),
                "customer_name": s.customer.full_name,
                "customer_zone": s.customer.zone,
                "seller_name": s.seller.full_name,
            }
            for s in Sale.objects.select_related("customer", "seller").order_by("-created_at", "-id")[:8]
        ]

        recent_customers = [
            {
                "id": c.id,
                "full_name": c.full_name,
                "email": c.email,
                "phone": c.phone,
                "zone": c.zone,
                "customer_type": c.customer_type,
                "status": c.status,
                "created_at": format_dt(c.created_at),
            }
            for c in Customer.objects.order_by("-created_at", "-id")[:6]
        ]

        recent_activity = [
            {
                "id": a.id,
                "action": a.action,
                "detail": a.detail,
                "created_at": format_dt(a.created_at),
                "user_name": a.user.full_name if a.user else "Sistema",
            }
            for a in ActivityLog.objects.select_related("user").order_by("-created_at", "-id")[:10]
        ]

        return Response(
            {
                "range": range_param,
                "kpis": {
                    "total_revenue": round(curr_revenue, 2),
                    "revenue_delta_pct": _pct_delta(curr_revenue, prev_revenue),
                    "total_sales": curr_sales_count,
                    "sales_delta_pct": _pct_delta(curr_sales_count, prev_sales_count),
                    "completed_sales": int(curr_agg["completed_sales"] or 0),
                    "new_customers": int(curr_new_cust),
                    "new_customers_delta_pct": _pct_delta(curr_new_cust, prev_new_cust),
                    "total_customers": int(total_customers),
                    "new_staff_users": int(new_staff_users),
                    "avg_ticket": curr_avg_ticket,
                    "avg_ticket_delta_pct": _pct_delta(curr_avg_ticket, prev_avg_ticket),
                    "low_stock_count": len(low_stock_products),
                    "pending_orders_count": int(pending_orders_count),
                },
                "sales_series": sales_series,
                "payment_breakdown": payment_breakdown,
                "top_products": top_products,
                "recent_sales": recent_sales,
                "recent_customers": recent_customers,
                "low_stock_products": low_stock_products,
                "recent_activity": recent_activity,
            }
        )


class ReportsOverviewView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        range_param, days = _get_range(request)
        now = timezone.localtime(timezone.now())
        start_dt = (now - timedelta(days=days)).replace(hour=0, minute=0, second=0, microsecond=0)

        exec_agg = Sale.objects.filter(created_at__gte=start_dt).aggregate(
            total_orders=Count("id"),
            total_revenue=Coalesce(Sum("total", filter=~Q(status="Cancelada")), Value(0.0), output_field=FloatField()),
            cancelled_orders=Count("id", filter=Q(status="Cancelada")),
            avg_ticket=Coalesce(Avg("total", filter=~Q(status="Cancelada")), Value(0.0), output_field=FloatField()),
        )

        seller_filter = Q(sales__created_at__gte=start_dt) & ~Q(sales__status="Cancelada")
        seller_leaderboard = [
            {
                "id": u.id,
                "full_name": u.full_name,
                "role": u.role,
                "sales_count": int(u.sales_count or 0),
                "revenue": round(float(u.revenue or 0.0), 2),
                "avg_ticket": round(float(u.avg_ticket or 0.0), 2),
            }
            for u in User.objects.annotate(
                sales_count=Count("sales", filter=seller_filter),
                revenue=Coalesce(Sum("sales__total", filter=seller_filter), Value(0.0), output_field=FloatField()),
                avg_ticket=Coalesce(Avg("sales__total", filter=seller_filter), Value(0.0), output_field=FloatField()),
            ).order_by("-revenue")
        ]

        zone_breakdown = [
            {
                "zone": r["customer__zone"],
                "sales_count": int(r["sales_count"] or 0),
                "revenue": round(float(r["revenue"] or 0.0), 2),
            }
            for r in Sale.objects.filter(created_at__gte=start_dt)
            .exclude(status="Cancelada")
            .values("customer__zone")
            .annotate(
                sales_count=Count("id"),
                revenue=Coalesce(Sum("total"), Value(0.0), output_field=FloatField()),
            )
            .order_by("-revenue")
        ]

        category_breakdown = [
            {
                "category": r["product__category"],
                "units_sold": int(r["units_sold"] or 0),
                "revenue": round(float(r["revenue"] or 0.0), 2),
            }
            for r in SaleItem.objects.filter(sale__created_at__gte=start_dt)
            .exclude(sale__status="Cancelada")
            .values("product__category")
            .annotate(
                units_sold=Coalesce(Sum("quantity"), Value(0)),
                revenue=Coalesce(Sum("line_total"), Value(0.0), output_field=FloatField()),
            )
            .order_by("-revenue")
        ]

        return Response(
            {
                "range": range_param,
                "summary": {
                    "total_orders": int(exec_agg["total_orders"] or 0),
                    "total_revenue": round(float(exec_agg["total_revenue"] or 0.0), 2),
                    "cancelled_orders": int(exec_agg["cancelled_orders"] or 0),
                    "avg_ticket": round(float(exec_agg["avg_ticket"] or 0.0), 2),
                },
                "seller_leaderboard": seller_leaderboard,
                "zone_breakdown": zone_breakdown,
                "category_breakdown": category_breakdown,
            }
        )


class ExportSalesCsvView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        headers = [
            "Factura",
            "Fecha",
            "Cliente",
            "Zona",
            "Vendedor",
            "Metodo de Pago",
            "Estado",
            "Subtotal",
            "IVA",
            "Total",
            "Direccion de Entrega",
        ]
        rows = [
            [
                s.invoice_number,
                format_dt(s.created_at),
                s.customer.full_name,
                s.customer.zone,
                s.seller.full_name,
                s.payment_method,
                s.status,
                s.subtotal,
                s.tax,
                s.total,
                s.delivery_address or s.customer.address,
            ]
            for s in Sale.objects.select_related("customer", "seller").order_by("-created_at")
        ]
        return _csv_response("edilgass_ventas.csv", headers, rows)


class ExportCustomersCsvView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        headers = [
            "ID",
            "Nombre",
            "Correo",
            "Telefono",
            "Direccion",
            "Zona",
            "Tipo",
            "Estado",
            "Fecha Registro",
            "Compras",
            "Total Gastado",
        ]
        non_cancelled = ~Q(sales__status="Cancelada")
        customers = Customer.objects.annotate(
            sales_count=Count("sales", filter=non_cancelled),
            total_spent=Coalesce(Sum("sales__total", filter=non_cancelled), Value(0.0), output_field=FloatField()),
        ).order_by("-created_at")
        rows = [
            [
                c.id,
                c.full_name,
                c.email,
                c.phone,
                c.address,
                c.zone,
                c.customer_type,
                c.status,
                format_dt(c.created_at),
                int(c.sales_count or 0),
                round(float(c.total_spent or 0.0), 2),
            ]
            for c in customers
        ]
        return _csv_response("edilgass_clientes.csv", headers, rows)


class ExportInventoryCsvView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        headers = ["SKU", "Producto", "Categoria", "Precio Unitario", "Stock Actual", "Stock Minimo", "Estado"]
        rows = [
            [
                p.sku,
                p.name,
                p.category,
                p.unit_price,
                p.stock,
                p.min_stock,
                "Activo" if p.is_active else "Inactivo",
            ]
            for p in Product.objects.order_by("category", "name")
        ]
        return _csv_response("edilgass_inventario.csv", headers, rows)
