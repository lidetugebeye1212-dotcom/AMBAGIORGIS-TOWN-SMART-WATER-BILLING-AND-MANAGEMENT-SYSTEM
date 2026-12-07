from django.urls import path
from . import views

app_name = "billing"

urlpatterns = [
    path("periods/", views.BillingPeriodListView.as_view(), name="period_list"),
    path("periods/add/", views.BillingPeriodCreateView.as_view(), name="period_add"),
    path("tariffs/", views.TariffListView.as_view(), name="tariff_list"),
    path("tariffs/add/", views.TariffCreateView.as_view(), name="tariff_add"),
    path("tariffs/<int:pk>/", views.TariffDetailView.as_view(), name="tariff_detail"),
    path("tariffs/<int:pk>/slabs/add/", views.add_tariff_slab_view, name="tariff_slab_add"),
    path("bills/", views.BillListView.as_view(), name="bill_list"),
    path("bills/generate/", views.generate_bills_view, name="bill_generate"),
    path("bills/<int:pk>/", views.BillDetailView.as_view(), name="bill_detail"),
    path("bills/<int:pk>/issue/", views.issue_bill_view, name="bill_issue"),
    path("bills/<int:pk>/adjust/", views.adjust_bill_view, name="bill_adjust"),
    path("bills/<int:pk>/cancel/", views.cancel_bill_view, name="bill_cancel"),
]
