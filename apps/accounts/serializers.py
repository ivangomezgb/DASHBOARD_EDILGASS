from rest_framework import serializers

from apps.accounts.models import User
from apps.core.models import format_dt


class PublicUserSerializer(serializers.ModelSerializer):
    last_login = serializers.SerializerMethodField()
    created_at = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = (
            "id",
            "full_name",
            "email",
            "role",
            "phone",
            "is_active",
            "last_login",
            "created_at",
        )

    def get_last_login(self, obj) -> str | None:
        return format_dt(obj.last_login) if obj.last_login else None

    def get_created_at(self, obj) -> str:
        return format_dt(obj.created_at)


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(min_length=1, write_only=True)

    def validate_email(self, value: str) -> str:
        return value.strip().lower()


class RegisterSerializer(serializers.Serializer):
    full_name = serializers.CharField(min_length=2, max_length=100)
    email = serializers.EmailField()
    password = serializers.CharField(min_length=6, max_length=100, write_only=True)
    phone = serializers.CharField(max_length=30, required=False, allow_blank=True, default="")

    def validate_email(self, value: str) -> str:
        return value.strip().lower()

    def validate_full_name(self, value: str) -> str:
        return value.strip()


class ProfileUpdateSerializer(serializers.Serializer):
    full_name = serializers.CharField(min_length=2, max_length=100)
    phone = serializers.CharField(max_length=30, required=False, allow_blank=True, default="")

    def validate_full_name(self, value: str) -> str:
        return value.strip()


class ChangePasswordSerializer(serializers.Serializer):
    current_password = serializers.CharField(min_length=1, write_only=True)
    new_password = serializers.CharField(min_length=6, max_length=100, write_only=True)


class StaffUserCreateSerializer(serializers.Serializer):
    full_name = serializers.CharField(min_length=2, max_length=100)
    email = serializers.EmailField()
    password = serializers.CharField(min_length=6, max_length=100, write_only=True)
    role = serializers.ChoiceField(choices=["admin", "vendedor"], default="vendedor")
    phone = serializers.CharField(max_length=30, required=False, allow_blank=True, default="")

    def validate_email(self, value: str) -> str:
        return value.strip().lower()

    def validate_full_name(self, value: str) -> str:
        return value.strip()


class StaffUserUpdateSerializer(serializers.Serializer):
    full_name = serializers.CharField(min_length=2, max_length=100, required=False)
    phone = serializers.CharField(max_length=30, required=False, allow_blank=True)
    role = serializers.ChoiceField(choices=["admin", "vendedor"], required=False)
    is_active = serializers.BooleanField(required=False)
