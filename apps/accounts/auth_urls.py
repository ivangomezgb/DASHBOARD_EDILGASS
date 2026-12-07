from django.urls import re_path

from apps.accounts.views import (
    ChangePasswordView,
    LoginView,
    MeView,
    ProfileUpdateView,
    RegisterView,
)

urlpatterns = [
    re_path(r"^login/?$", LoginView.as_view(), name="auth-login"),
    re_path(r"^register/?$", RegisterView.as_view(), name="auth-register"),
    re_path(r"^me/?$", MeView.as_view(), name="auth-me"),
    re_path(r"^profile/?$", ProfileUpdateView.as_view(), name="auth-profile"),
    re_path(r"^change-password/?$", ChangePasswordView.as_view(), name="auth-change-password"),
]
