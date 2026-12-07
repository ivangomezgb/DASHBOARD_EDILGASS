from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import NotFound, ValidationError

from apps.core.models import log_activity
from apps.customers.models import Customer
from apps.inventory.models import Product
from apps.sales.models import Sale, SaleItem


def generate_invoice_number() -> str:
    year_str = timezone.localtime(timezone.now()).strftime("%Y")
    prefix = f"EG-{year_str}-"
    last = Sale.objects.filter(invoice_number__startswith=prefix).order_by("-id").first()
    if last:
        try:
            seq = int(last.invoice_number.split("-")[-1]) + 1
        except ValueError:
            seq = Sale.objects.count() + 1
    else:
        seq = 1
    return f"{prefix}{seq:04d}"


@transaction.atomic
def create_sale(user, validated_data: dict) -> Sale:
    """Create a sale inside an atomic transaction, validating and deducting stock."""
    customer = Customer.objects.filter(pk=validated_data["customer_id"]).first()
    if customer is None:
        raise NotFound("Cliente no encontrado.")

    qty_by_product: dict[int, int] = {}
    for item in validated_data["items"]:
        pid = item["product_id"]
        qty_by_product[pid] = qty_by_product.get(pid, 0) + item["quantity"]

    resolved = []
    subtotal = 0.0
    sale_status = validated_data.get("status", "Completada")

    for pid, qty in qty_by_product.items():
        product = Product.objects.select_for_update().filter(pk=pid, is_active=True).first()
        if product is None:
            raise NotFound(f"Producto ID {pid} no disponible.")
        if sale_status != "Cancelada" and product.category != "Servicios":
            if product.stock < qty:
                raise ValidationError(
                    {
                        "detail": (
                            f"Stock insuficiente para '{product.name}' "
                            f"(disponible: {product.stock}, solicitado: {qty})."
                        )
                    }
                )
        line_total = round(float(product.unit_price) * qty, 2)
        subtotal += line_total
        resolved.append((product, qty, line_total))

    subtotal = round(subtotal, 2)
    tax_rate = float(validated_data.get("tax_rate", 0.0))
    tax = round(subtotal * tax_rate, 2)
    total = round(subtotal + tax, 2)
    invoice_number = generate_invoice_number()
    delivery_address = (validated_data.get("delivery_address") or "").strip() or customer.address

    sale = Sale.objects.create(
        invoice_number=invoice_number,
        customer=customer,
        seller=user,
        subtotal=subtotal,
        tax=tax,
        total=total,
        payment_method=validated_data.get("payment_method", "Efectivo"),
        status=sale_status,
        delivery_address=delivery_address,
        notes=(validated_data.get("notes") or "").strip(),
    )

    for product, qty, line_total in resolved:
        SaleItem.objects.create(
            sale=sale,
            product=product,
            product_name=product.name,
            quantity=qty,
            unit_price=product.unit_price,
            line_total=line_total,
        )
        if sale_status != "Cancelada" and product.category != "Servicios":
            product.stock -= qty
            product.save(update_fields=["stock"])

    log_activity(
        user,
        "Nueva venta",
        f"Factura {invoice_number} para {customer.full_name} por {total:,.0f}.",
    )
    return sale


@transaction.atomic
def update_sale_status(user, sale: Sale, new_status: str) -> Sale:
    """Update sale status and restore/deduct stock when toggling Cancelada."""
    old_status = sale.status
    if old_status == new_status:
        return sale

    items = list(sale.items.select_related("product").all())

    if old_status != "Cancelada" and new_status == "Cancelada":
        for item in items:
            if item.product.category != "Servicios":
                item.product.stock += item.quantity
                item.product.save(update_fields=["stock"])
    elif old_status == "Cancelada" and new_status != "Cancelada":
        for item in items:
            if item.product.category != "Servicios" and item.product.stock < item.quantity:
                raise ValidationError(
                    {
                        "detail": (
                            f"Stock insuficiente para reactivar '{item.product.name}' "
                            f"(disponible: {item.product.stock})."
                        )
                    }
                )
        for item in items:
            if item.product.category != "Servicios":
                item.product.stock -= item.quantity
                item.product.save(update_fields=["stock"])

    sale.status = new_status
    sale.save(update_fields=["status"])
    log_activity(
        user,
        "Estado de venta",
        f"{sale.invoice_number} cambió de {old_status} a {new_status}.",
    )
    return sale


@transaction.atomic
def delete_sale(user, sale: Sale) -> str:
    """Delete a sale, restoring stock first if not cancelled."""
    invoice = sale.invoice_number
    if sale.status != "Cancelada":
        for item in sale.items.select_related("product").all():
            if item.product.category != "Servicios":
                item.product.stock += item.quantity
                item.product.save(update_fields=["stock"])
    sale.delete()
    log_activity(user, "Venta eliminada", f"Factura {invoice} eliminada del registro.")
    return invoice
