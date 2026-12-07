from django.urls import path
from . import views

app_name = "payments"

urlpatterns = [
    path("", views.BankTransactionListView.as_view(), name="list"),
    path("record/", views.record_transaction_view, name="record"),
    path("<int:pk>/", views.BankTransactionDetailView.as_view(), name="detail"),
    path("<int:pk>/verify/", views.verify_transaction_view, name="verify"),
    path("<int:pk>/reject/", views.reject_transaction_view, name="reject"),
    path("<int:pk>/allocate/", views.allocate_payment_view, name="allocate"),
    path("<int:pk>/reverse/", views.reverse_transaction_view, name="reverse"),
    path("<int:pk>/reconcile/", views.reconcile_transaction_view, name="reconcile"),
    path("receipts/<int:pk>/", views.receipt_view, name="receipt"),
]
