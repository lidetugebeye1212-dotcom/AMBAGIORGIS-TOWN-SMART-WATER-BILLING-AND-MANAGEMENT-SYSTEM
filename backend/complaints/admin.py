from django.contrib import admin
from .models import Complaint


@admin.register(Complaint)
class ComplaintAdmin(admin.ModelAdmin):
    list_display = ("complaint_number", "customer", "category", "status", "assigned_to", "created_at")
    list_filter = ("status", "category")
    search_fields = ("complaint_number", "customer__customer_code", "customer__full_name")
