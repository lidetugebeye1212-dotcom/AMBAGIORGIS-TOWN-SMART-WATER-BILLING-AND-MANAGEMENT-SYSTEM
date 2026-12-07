from django.contrib import admin
from .models import BankTransaction, PaymentAllocation


@admin.register(BankTransaction)
class BankTransactionAdmin(admin.ModelAdmin):
    list_display = ("transaction_reference", "customer", "bank_name", "amount", "allocated_amount", "transaction_date", "status", "reconciled")
    list_filter = ("status", "reconciled", "bank_name")
    search_fields = ("transaction_reference", "customer__customer_code", "customer__full_name")


@admin.register(PaymentAllocation)
class PaymentAllocationAdmin(admin.ModelAdmin):
    list_display = ("receipt_number", "transaction", "bill", "amount", "allocated_at", "is_reversed")
    list_filter = ("is_reversed",)
    search_fields = ("receipt_number", "transaction__transaction_reference", "bill__bill_number")
