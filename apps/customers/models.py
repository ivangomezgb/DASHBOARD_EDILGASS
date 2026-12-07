from django.db import models

from apps.core.models import TimeStampedModel


class Customer(TimeStampedModel):
    """EDILGASS customer with segmentation and accessibility/inclusion support."""

    TYPE_CHOICES = [
        ("Residencial", "Residencial"),
        ("Comercial", "Comercial"),
        ("Industrial", "Industrial"),
    ]
    STATUS_CHOICES = [
        ("Activo", "Activo"),
        ("Inactivo", "Inactivo"),
    ]

    full_name = models.CharField(max_length=120)
    email = models.EmailField(unique=True)
    phone = models.CharField(max_length=30)
    address = models.CharField(max_length=200)
    zone = models.CharField(max_length=60, default="Centro")
    customer_type = models.CharField(max_length=20, choices=TYPE_CHOICES, default="Residencial")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="Activo")
    accessibility_needs = models.CharField(max_length=120, default="Ninguna")
    preferred_contact = models.CharField(max_length=60, default="Teléfono")
    priority_delivery = models.BooleanField(default=False)

    class Meta:
        ordering = ["-created_at", "-id"]
        verbose_name = "Cliente"
        verbose_name_plural = "Clientes"

    def __str__(self) -> str:
        return f"{self.full_name} ({self.zone})"
