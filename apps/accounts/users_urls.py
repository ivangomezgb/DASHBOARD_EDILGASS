from django.urls import re_path

from apps.accounts.views import StaffUserDetailView, StaffUsersView

urlpatterns = [
    re_path(r"^$", StaffUsersView.as_view(), name="staff-users-list"),
    re_path(r"^(?P<user_id>\d+)/?$", StaffUserDetailView.as_view(), name="staff-users-detail"),
]
