from django.db import models

from apps.core.models import TimeStampedModel


class Product(TimeStampedModel):
    """EDILGASS catalog item (cylinders, refills, accessories, services)."""

    CATEGORY_CHOICES = [
        ("Cilindros GLP", "Cilindros GLP"),
        ("Recargas", "Recargas"),
        ("Accesorios", "Accesorios"),
        ("Servicios", "Servicios"),
    ]

    sku = models.CharField(max_length=40, unique=True)
    name = models.CharField(max_length=120)
    category = models.CharField(max_length=30, choices=CATEGORY_CHOICES)
    description = models.CharField(max_length=300, blank=True, default="")
    unit_price = models.FloatField()
    stock = models.IntegerField(default=0)
    min_stock = models.IntegerField(default=5)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["category", "name"]
        verbose_name = "Producto"
        verbose_name_plural = "Productos"

    @property
    def low_stock(self) -> bool:
        return self.category != "Servicios" and self.stock <= self.min_stock

    def __str__(self) -> str:
        return f"{self.sku} — {self.name}"
