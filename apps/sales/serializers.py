from rest_framework import serializers

from apps.core.models import format_dt
from apps.sales.models import Sale


class SaleItemCreateSerializer(serializers.Serializer):
    product_id = serializers.IntegerField(min_value=1)
    quantity = serializers.IntegerField(min_value=1, max_value=10000)


class SaleCreateSerializer(serializers.Serializer):
    customer_id = serializers.IntegerField(min_value=1)
    payment_method = serializers.ChoiceField(
        choices=["Efectivo", "Transferencia", "Tarjeta", "Crédito"],
        default="Efectivo",
    )
    status = serializers.ChoiceField(
        choices=["Completada", "Pendiente", "En Ruta", "Cancelada"],
        default="Completada",
    )
    delivery_address = serializers.CharField(max_length=220, required=False, allow_blank=True, default="")
    notes = serializers.CharField(max_length=400, required=False, allow_blank=True, default="")
    tax_rate = serializers.FloatField(min_value=0.0, max_value=0.5, required=False, default=0.0)
    items = SaleItemCreateSerializer(many=True, min_length=1)


class SaleStatusUpdateSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=["Completada", "Pendiente", "En Ruta", "Cancelada"])


def serialize_sale_detail(sale: Sale) -> dict:
    """Serialize a Sale with nested customer (including inclusion fields), seller, and items."""
    items = [
        {
            "id": it.id,
            "product_id": it.product_id,
            "product_name": it.product_name,
            "quantity": it.quantity,
            "unit_price": it.unit_price,
            "line_total": it.line_total,
            "sku": it.product.sku if it.product else "",
            "category": it.product.category if it.product else "",
        }
        for it in sale.items.select_related("product").all()
    ]

    return {
        "id": sale.id,
        "invoice_number": sale.invoice_number,
        "subtotal": sale.subtotal,
        "tax": sale.tax,
        "total": sale.total,
        "payment_method": sale.payment_method,
        "status": sale.status,
        "delivery_address": sale.delivery_address or sale.customer.address,
        "notes": sale.notes or "",
        "created_at": format_dt(sale.created_at),
        "customer": {
            "id": sale.customer_id,
            "full_name": sale.customer.full_name,
            "email": sale.customer.email,
            "phone": sale.customer.phone,
            "address": sale.customer.address,
            "zone": sale.customer.zone,
            "customer_type": sale.customer.customer_type,
            "accessibility_needs": sale.customer.accessibility_needs,
            "preferred_contact": sale.customer.preferred_contact,
            "priority_delivery": bool(sale.customer.priority_delivery),
        },
        "seller": {
            "id": sale.seller_id,
            "full_name": sale.seller.full_name,
            "email": sale.seller.email,
        },
        "items": items,
    }
