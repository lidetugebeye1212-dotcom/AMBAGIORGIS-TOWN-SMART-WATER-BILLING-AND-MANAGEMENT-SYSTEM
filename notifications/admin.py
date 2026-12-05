from django.contrib import admin
from .models import Notification


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ("notification_type", "customer", "title", "status", "sent_at", "created_at")
    list_filter = ("notification_type", "status")
    search_fields = ("title", "customer__customer_code", "dedup_key")
