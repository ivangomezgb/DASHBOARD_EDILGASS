from django.urls import re_path

from apps.accessibility.views import (
    AccessibilityPreferencesResetView,
    AccessibilityPreferencesView,
    InclusionSummaryView,
)

urlpatterns = [
    re_path(r"^preferences/?$", AccessibilityPreferencesView.as_view(), name="a11y-prefs"),
    re_path(r"^preferences/reset/?$", AccessibilityPreferencesResetView.as_view(), name="a11y-prefs-reset"),
    re_path(r"^inclusion/summary/?$", InclusionSummaryView.as_view(), name="a11y-inclusion-summary"),
]
