from django.conf import settings
from django.db import models

from apps.core.models import TimeStampedModel
from apps.customers.models import Customer
from apps.inventory.models import Product


class Sale(TimeStampedModel):
    """EDILGASS sales order / invoice."""

    PAYMENT_CHOICES = [
        ("Efectivo", "Efectivo"),
        ("Transferencia", "Transferencia"),
        ("Tarjeta", "Tarjeta"),
        ("Crédito", "Crédito"),
    ]
    STATUS_CHOICES = [
        ("Completada", "Completada"),
        ("Pendiente", "Pendiente"),
        ("En Ruta", "En Ruta"),
        ("Cancelada", "Cancelada"),
    ]

    invoice_number = models.CharField(max_length=40, unique=True)
    customer = models.ForeignKey(Customer, on_delete=models.PROTECT, related_name="sales")
    seller = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="sales")
    subtotal = models.FloatField()
    tax = models.FloatField(default=0.0)
    total = models.FloatField()
    payment_method = models.CharField(max_length=20, choices=PAYMENT_CHOICES, default="Efectivo")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="Completada")
    delivery_address = models.CharField(max_length=220, blank=True, default="")
    notes = models.TextField(blank=True, default="")

    class Meta:
        ordering = ["-created_at", "-id"]
        verbose_name = "Venta"
        verbose_name_plural = "Ventas"

    def __str__(self) -> str:
        return f"{self.invoice_number} — {self.customer.full_name}"


class SaleItem(models.Model):
    """Line item belonging to a Sale."""

    sale = models.ForeignKey(Sale, on_delete=models.CASCADE, related_name="items")
    product = models.ForeignKey(Product, on_delete=models.PROTECT, related_name="sale_items")
    product_name = models.CharField(max_length=120)
    quantity = models.IntegerField()
    unit_price = models.FloatField()
    line_total = models.FloatField()

    class Meta:
        ordering = ["id"]
        verbose_name = "Ítem de venta"
        verbose_name_plural = "Ítems de venta"

    def __str__(self) -> str:
        return f"{self.product_name} x{self.quantity}"
