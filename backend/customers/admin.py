from django.contrib import admin
from .models import Customer


@admin.register(Customer)
class CustomerAdmin(admin.ModelAdmin):
    list_display = ("customer_code", "full_name", "phone_number", "category", "status", "assigned_reader", "registration_date")
    list_filter = ("category", "status")
    search_fields = ("customer_code", "full_name", "phone_number", "address")
    readonly_fields = ("customer_code", "registration_date", "created_at", "updated_at")
