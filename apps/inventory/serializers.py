from rest_framework import serializers

from apps.core.models import format_dt
from apps.inventory.models import Product


class ProductSerializer(serializers.ModelSerializer):
    low_stock = serializers.SerializerMethodField()
    created_at = serializers.SerializerMethodField()

    class Meta:
        model = Product
        fields = (
            "id",
            "sku",
            "name",
            "category",
            "description",
            "unit_price",
            "stock",
            "min_stock",
            "is_active",
            "low_stock",
            "created_at",
        )

    def get_low_stock(self, obj) -> bool:
        return obj.low_stock

    def get_created_at(self, obj) -> str:
        return format_dt(obj.created_at)


class ProductCreateSerializer(serializers.Serializer):
    sku = serializers.CharField(min_length=2, max_length=40)
    name = serializers.CharField(min_length=2, max_length=120)
    category = serializers.ChoiceField(choices=["Cilindros GLP", "Recargas", "Accesorios", "Servicios"])
    description = serializers.CharField(max_length=300, required=False, allow_blank=True, default="")
    unit_price = serializers.FloatField(min_value=0.01)
    stock = serializers.IntegerField(min_value=0, required=False, default=0)
    min_stock = serializers.IntegerField(min_value=0, required=False, default=5)


class ProductUpdateSerializer(serializers.Serializer):
    sku = serializers.CharField(min_length=2, max_length=40, required=False)
    name = serializers.CharField(min_length=2, max_length=120, required=False)
    category = serializers.ChoiceField(
        choices=["Cilindros GLP", "Recargas", "Accesorios", "Servicios"],
        required=False,
    )
    description = serializers.CharField(max_length=300, required=False, allow_blank=True)
    unit_price = serializers.FloatField(min_value=0.01, required=False)
    stock = serializers.IntegerField(min_value=0, required=False)
    min_stock = serializers.IntegerField(min_value=0, required=False)
    is_active = serializers.BooleanField(required=False)


class StockAdjustSerializer(serializers.Serializer):
    delta = serializers.IntegerField(required=False, allow_null=True)
    set_stock = serializers.IntegerField(min_value=0, required=False, allow_null=True)
