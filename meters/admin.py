from django.contrib import admin
from .models import MeterReading, MeterReplacementHistory, WaterMeter


@admin.register(WaterMeter)
class WaterMeterAdmin(admin.ModelAdmin):
    list_display = ("meter_number", "customer", "installation_date", "initial_reading", "status")
    list_filter = ("status",)
    search_fields = ("meter_number", "customer__customer_code", "customer__full_name")


@admin.register(MeterReplacementHistory)
class MeterReplacementHistoryAdmin(admin.ModelAdmin):
    list_display = ("customer", "old_meter", "new_meter", "replacement_date", "recorded_by")
    search_fields = ("old_meter__meter_number", "new_meter__meter_number", "customer__customer_code")


@admin.register(MeterReading)
class MeterReadingAdmin(admin.ModelAdmin):
    list_display = ("meter", "billing_period", "reading_date", "previous_reading", "current_reading", "consumption", "status", "is_suspicious")
    list_filter = ("status", "is_suspicious", "billing_period")
    search_fields = ("meter__meter_number", "meter__customer__customer_code")
