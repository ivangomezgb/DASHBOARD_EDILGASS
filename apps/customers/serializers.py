from rest_framework import serializers

from apps.core.models import format_dt
from apps.customers.models import Customer


class CustomerSerializer(serializers.ModelSerializer):
    created_at = serializers.SerializerMethodField()

    class Meta:
        model = Customer
        fields = (
            "id",
            "full_name",
            "email",
            "phone",
            "address",
            "zone",
            "customer_type",
            "status",
            "accessibility_needs",
            "preferred_contact",
            "priority_delivery",
            "created_at",
        )

    def get_created_at(self, obj) -> str:
        return format_dt(obj.created_at)


class CustomerCreateSerializer(serializers.Serializer):
    full_name = serializers.CharField(min_length=2, max_length=120)
    email = serializers.EmailField()
    phone = serializers.CharField(min_length=5, max_length=30)
    address = serializers.CharField(min_length=3, max_length=200)
    zone = serializers.CharField(min_length=2, max_length=60, required=False, default="Centro")
    customer_type = serializers.ChoiceField(
        choices=["Residencial", "Comercial", "Industrial"],
        required=False,
        default="Residencial",
    )
    status = serializers.ChoiceField(choices=["Activo", "Inactivo"], required=False, default="Activo")
    accessibility_needs = serializers.CharField(max_length=120, required=False, allow_blank=True, default="Ninguna")
    preferred_contact = serializers.CharField(max_length=60, required=False, allow_blank=True, default="Teléfono")
    priority_delivery = serializers.BooleanField(required=False, default=False)

    def validate_email(self, value: str) -> str:
        return value.strip().lower()


class CustomerUpdateSerializer(serializers.Serializer):
    full_name = serializers.CharField(min_length=2, max_length=120, required=False)
    email = serializers.EmailField(required=False)
    phone = serializers.CharField(min_length=5, max_length=30, required=False)
    address = serializers.CharField(min_length=3, max_length=200, required=False)
    zone = serializers.CharField(min_length=2, max_length=60, required=False)
    customer_type = serializers.ChoiceField(
        choices=["Residencial", "Comercial", "Industrial"],
        required=False,
    )
    status = serializers.ChoiceField(choices=["Activo", "Inactivo"], required=False)
    accessibility_needs = serializers.CharField(max_length=120, required=False, allow_blank=True)
    preferred_contact = serializers.CharField(max_length=60, required=False, allow_blank=True)
    priority_delivery = serializers.BooleanField(required=False)

    def validate_email(self, value: str) -> str:
        return value.strip().lower()
