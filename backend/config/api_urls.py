from django.urls import include, path
from rest_framework.routers import DefaultRouter
from . import api_views

router = DefaultRouter()
router.register("customers", api_views.CustomerViewSet, basename="api-customers")
router.register("meters", api_views.WaterMeterViewSet, basename="api-meters")
router.register("readings", api_views.MeterReadingViewSet, basename="api-readings")
router.register("periods", api_views.BillingPeriodViewSet, basename="api-periods")
router.register("tariffs", api_views.TariffViewSet, basename="api-tariffs")
router.register("bills", api_views.BillViewSet, basename="api-bills")
router.register("payments", api_views.BankTransactionViewSet, basename="api-payments")
router.register("complaints", api_views.ComplaintViewSet, basename="api-complaints")
router.register("notifications", api_views.NotificationViewSet, basename="api-notifications")
router.register("audit", api_views.AuditLogViewSet, basename="api-audit")

urlpatterns = [
    path("auth/login/", api_views.api_login, name="api-login"),
    path("auth/logout/", api_views.api_logout, name="api-logout"),
    path("auth/me/", api_views.api_me, name="api-me"),
    path("dashboard/", api_views.api_dashboard_overview, name="api-dashboard"),
    path("", include(router.urls)),
]
