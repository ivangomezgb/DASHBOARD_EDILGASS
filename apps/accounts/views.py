from django.db.models import Count, FloatField, Q, Sum, Value
from django.db.models.functions import Coalesce
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken

from apps.accounts.models import User
from apps.accounts.serializers import (
    ChangePasswordSerializer,
    LoginSerializer,
    ProfileUpdateSerializer,
    PublicUserSerializer,
    RegisterSerializer,
    StaffUserCreateSerializer,
    StaffUserUpdateSerializer,
)
from apps.core.models import format_dt, log_activity
from apps.core.permissions import IsAdminRole


def _token_payload(user: User) -> dict:
    refresh = RefreshToken.for_user(user)
    return {
        "access_token": str(refresh.access_token),
        "refresh_token": str(refresh),
        "token_type": "bearer",
        "user": PublicUserSerializer(user).data,
    }


class LoginView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = serializer.validated_data["email"]
        password = serializer.validated_data["password"]

        user = User.objects.filter(email=email).first()
        if user is None or not user.check_password(password):
            return Response(
                {"detail": "Correo o contraseña incorrectos."},
                status=status.HTTP_401_UNAUTHORIZED,
            )
        if not user.is_active:
            return Response(
                {"detail": "Tu cuenta está desactivada. Contacta al administrador."},
                status=status.HTTP_403_FORBIDDEN,
            )

        user.last_login = timezone.now()
        user.save(update_fields=["last_login"])
        log_activity(user, "Inicio de sesión", f"{user.full_name} ingresó al sistema.")
        return Response(_token_payload(user))


class RegisterView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        if User.objects.filter(email=data["email"]).exists():
            return Response(
                {"detail": "Ya existe una cuenta registrada con ese correo electrónico."},
                status=status.HTTP_409_CONFLICT,
            )

        user = User.objects.create_user(
            email=data["email"],
            password=data["password"],
            full_name=data["full_name"],
            phone=data.get("phone", ""),
            role="vendedor",
        )
        user.last_login = timezone.now()
        user.save(update_fields=["last_login"])
        log_activity(user, "Nuevo registro", f"Nuevo usuario registrado: {user.full_name}.")
        return Response(_token_payload(user), status=status.HTTP_201_CREATED)


class MeView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response({"user": PublicUserSerializer(request.user).data})


class ProfileUpdateView(APIView):
    permission_classes = [IsAuthenticated]

    def put(self, request):
        serializer = ProfileUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        request.user.full_name = serializer.validated_data["full_name"]
        request.user.phone = serializer.validated_data.get("phone", "")
        request.user.save(update_fields=["full_name", "phone"])
        log_activity(request.user, "Perfil actualizado", f"{request.user.full_name} actualizó su perfil.")
        return Response({"user": PublicUserSerializer(request.user).data})


class ChangePasswordView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = ChangePasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        if not request.user.check_password(serializer.validated_data["current_password"]):
            return Response(
                {"detail": "La contraseña actual no es correcta."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        request.user.set_password(serializer.validated_data["new_password"])
        request.user.save(update_fields=["password"])
        log_activity(request.user, "Cambio de contraseña", "Contraseña actualizada correctamente.")
        return Response({"message": "Contraseña actualizada exitosamente."})


class StaffUsersView(APIView):
    def get_permissions(self):
        if self.request.method == "POST":
            return [IsAdminRole()]
        return [IsAuthenticated()]

    def get(self, request):
        non_cancelled = ~Q(sales__status="Cancelada")
        users = (
            User.objects.annotate(
                sales_count=Count("sales", filter=non_cancelled),
                total_revenue=Coalesce(
                    Sum("sales__total", filter=non_cancelled),
                    Value(0.0),
                    output_field=FloatField(),
                ),
            )
            .order_by("-created_at", "id")
        )
        items = [
            {
                "id": u.id,
                "full_name": u.full_name,
                "email": u.email,
                "role": u.role,
                "phone": u.phone or "",
                "is_active": bool(u.is_active),
                "last_login": format_dt(u.last_login) if u.last_login else None,
                "created_at": format_dt(u.created_at),
                "sales_count": int(u.sales_count or 0),
                "total_revenue": round(float(u.total_revenue or 0.0), 2),
            }
            for u in users
        ]
        return Response({"items": items})

    def post(self, request):
        serializer = StaffUserCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        if User.objects.filter(email=data["email"]).exists():
            return Response(
                {"detail": "Ya existe un usuario con ese correo electrónico."},
                status=status.HTTP_409_CONFLICT,
            )

        user = User.objects.create_user(
            email=data["email"],
            password=data["password"],
            full_name=data["full_name"],
            phone=data.get("phone", ""),
            role=data["role"],
            is_staff=(data["role"] == "admin"),
        )
        log_activity(
            request.user,
            "Usuario staff creado",
            f"{user.full_name} agregado con rol {user.role}.",
        )
        return Response({"user": PublicUserSerializer(user).data}, status=status.HTTP_201_CREATED)


class StaffUserDetailView(APIView):
    permission_classes = [IsAdminRole]

    def patch(self, request, user_id: int):
        target = get_object_or_404(User, pk=user_id)
        serializer = StaffUserUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        if target.id == request.user.id:
            if data.get("is_active") is False:
                return Response(
                    {"detail": "No puedes desactivar tu propia cuenta."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            if "role" in data and data["role"] != "admin":
                return Response(
                    {"detail": "No puedes quitarte el rol de administrador."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

        if "full_name" in data:
            target.full_name = data["full_name"].strip()
        if "phone" in data:
            target.phone = data["phone"]
        if "role" in data:
            target.role = data["role"]
            target.is_staff = data["role"] == "admin"
        if "is_active" in data:
            target.is_active = data["is_active"]

        target.save()
        log_activity(
            request.user,
            "Usuario staff actualizado",
            f"Permisos/datos de {target.full_name} actualizados.",
        )
        return Response({"user": PublicUserSerializer(target).data})
