from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

from . import dashboard_views

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", dashboard_views.dashboard_overview_view, name="dashboard"),
    path("reports/", dashboard_views.reports_index_view, name="reports"),
    path("reports/export/csv/<str:report_type>/", dashboard_views.export_report_csv_view, name="export_csv"),
    path("reports/export/pdf/outstanding/", dashboard_views.export_outstanding_pdf_view, name="export_pdf_outstanding"),
    path("accounts/", include("accounts.urls")),
    path("customers/", include("customers.urls")),
    path("meters/", include("meters.urls")),
    path("billing/", include("billing.urls")),
    path("payments/", include("payments.urls")),
    path("complaints/", include("complaints.urls")),
    path("notifications/", include("notifications.urls")),
    path("audit/", include("audit.urls")),
    path("api/v1/", include("config.api_urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
