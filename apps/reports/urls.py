from django.urls import re_path

from apps.reports.views import (
    DashboardSummaryView,
    ExportCustomersCsvView,
    ExportInventoryCsvView,
    ExportSalesCsvView,
    ReportsOverviewView,
)

urlpatterns = [
    re_path(r"^dashboard/summary/?$", DashboardSummaryView.as_view(), name="dashboard-summary"),
    re_path(r"^reports/overview/?$", ReportsOverviewView.as_view(), name="reports-overview"),
    re_path(r"^reports/export/sales\.csv/?$", ExportSalesCsvView.as_view(), name="export-sales-csv"),
    re_path(r"^reports/export/customers\.csv/?$", ExportCustomersCsvView.as_view(), name="export-customers-csv"),
    re_path(r"^reports/export/inventory\.csv/?$", ExportInventoryCsvView.as_view(), name="export-inventory-csv"),
]
