from django.urls import path
from . import views

app_name = "customers"

urlpatterns = [
    path("", views.CustomerListView.as_view(), name="list"),
    path("add/", views.CustomerCreateView.as_view(), name="add"),
    path("<int:pk>/", views.CustomerDetailView.as_view(), name="detail"),
    path("<int:pk>/edit/", views.CustomerUpdateView.as_view(), name="edit"),
    path("<int:pk>/deactivate/", views.customer_deactivate_view, name="deactivate"),
    path("<int:pk>/telegram-otp/", views.generate_telegram_otp_view, name="telegram_otp"),
    path("<int:pk>/reactivate/", views.customer_reactivate_view, name="reactivate"),
]
