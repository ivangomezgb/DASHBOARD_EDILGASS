from django.db.models import F, Q
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.models import log_activity
from apps.core.permissions import IsAdminRole
from apps.inventory.models import Product
from apps.inventory.serializers import (
    ProductCreateSerializer,
    ProductSerializer,
    ProductUpdateSerializer,
    StockAdjustSerializer,
)


class ProductListCreateView(APIView):
    def get_permissions(self):
        if self.request.method == "POST":
            return [IsAdminRole()]
        return [IsAuthenticated()]

    def get(self, request):
        search = (request.query_params.get("search") or "").strip()
        category = request.query_params.get("category")
        low_stock_only = (request.query_params.get("low_stock_only") or "").lower() in ("1", "true", "yes")
        include_inactive = (request.query_params.get("include_inactive") or "").lower() in ("1", "true", "yes")

        qs = Product.objects.all()
        if not include_inactive:
            qs = qs.filter(is_active=True)
        if search:
            qs = qs.filter(Q(sku__icontains=search) | Q(name__icontains=search) | Q(description__icontains=search))
        if category and category != "Todas":
            qs = qs.filter(category=category)
        if low_stock_only:
            qs = qs.filter(~Q(category="Servicios"), stock__lte=F("min_stock"))

        low_stock_count = Product.objects.filter(is_active=True).filter(
            ~Q(category="Servicios"), stock__lte=F("min_stock")
        ).count()

        return Response(
            {
                "items": ProductSerializer(qs.order_by("category", "name"), many=True).data,
                "low_stock_count": low_stock_count,
            }
        )

    def post(self, request):
        serializer = ProductCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        sku_clean = data["sku"].strip().upper()
        if Product.objects.filter(sku=sku_clean).exists():
            return Response(
                {"detail": f"Ya existe un producto con SKU '{sku_clean}'."},
                status=status.HTTP_409_CONFLICT,
            )

        product = Product.objects.create(
            sku=sku_clean,
            name=data["name"].strip(),
            category=data["category"],
            description=(data.get("description") or "").strip(),
            unit_price=round(float(data["unit_price"]), 2),
            stock=data.get("stock", 0),
            min_stock=data.get("min_stock", 5),
            is_active=True,
        )
        log_activity(request.user, "Producto creado", f"{product.name} ({product.sku}) agregado.")
        return Response({"product": ProductSerializer(product).data}, status=status.HTTP_201_CREATED)


class ProductDetailView(APIView):
    permission_classes = [IsAdminRole]

    def put(self, request, product_id: int):
        product = get_object_or_404(Product, pk=product_id)
        serializer = ProductUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        if "sku" in data:
            new_sku = data["sku"].strip().upper()
            if new_sku != product.sku and Product.objects.filter(sku=new_sku).exclude(pk=product_id).exists():
                return Response(
                    {"detail": f"El SKU '{new_sku}' ya está en uso."},
                    status=status.HTTP_409_CONFLICT,
                )
            product.sku = new_sku
        if "name" in data:
            product.name = data["name"].strip()
        if "category" in data:
            product.category = data["category"]
        if "description" in data:
            product.description = data["description"].strip()
        if "unit_price" in data:
            product.unit_price = round(float(data["unit_price"]), 2)
        if "stock" in data:
            product.stock = data["stock"]
        if "min_stock" in data:
            product.min_stock = data["min_stock"]
        if "is_active" in data:
            product.is_active = data["is_active"]

        product.save()
        log_activity(request.user, "Producto actualizado", f"{product.name} ({product.sku}) modificado.")
        return Response({"product": ProductSerializer(product).data})

    def delete(self, request, product_id: int):
        product = get_object_or_404(Product, pk=product_id)
        if product.sale_items.exists():
            product.is_active = False
            product.save(update_fields=["is_active"])
            log_activity(request.user, "Producto archivado", f"{product.name} desactivado.")
            return Response({"message": "Producto archivado porque tiene ventas históricas.", "soft_deleted": True})

        name = product.name
        product.delete()
        log_activity(request.user, "Producto eliminado", f"{name} eliminado.")
        return Response({"message": "Producto eliminado permanentemente.", "soft_deleted": False})


class ProductStockAdjustView(APIView):
    permission_classes = [IsAdminRole]

    def patch(self, request, product_id: int):
        product = get_object_or_404(Product, pk=product_id)
        serializer = StockAdjustSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        if data.get("delta") is None and data.get("set_stock") is None:
            return Response(
                {"detail": "Debes indicar 'delta' o 'set_stock'."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        old_stock = product.stock
        new_stock = data["set_stock"] if data.get("set_stock") is not None else old_stock + int(data["delta"])
        if new_stock < 0:
            return Response(
                {"detail": "El stock no puede ser negativo."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        product.stock = new_stock
        product.save(update_fields=["stock"])
        log_activity(
            request.user,
            "Ajuste de inventario",
            f"Stock de {product.name} actualizado de {old_stock} a {new_stock}.",
        )
        return Response({"product": ProductSerializer(product).data})
