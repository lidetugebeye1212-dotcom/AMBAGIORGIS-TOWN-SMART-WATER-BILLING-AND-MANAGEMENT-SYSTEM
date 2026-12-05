from django.contrib import admin
from .models import Bill, BillItem, BillingPeriod, Tariff, TariffSlab


class TariffSlabInline(admin.TabularInline):
    model = TariffSlab
    extra = 1


@admin.register(Tariff)
class TariffAdmin(admin.ModelAdmin):
    list_display = ("name", "category", "fixed_charge", "effective_from", "effective_to", "is_active")
    list_filter = ("category", "is_active")
    inlines = [TariffSlabInline]


@admin.register(BillingPeriod)
class BillingPeriodAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "start_date", "end_date", "due_date", "is_closed")
    list_filter = ("is_closed",)


class BillItemInline(admin.TabularInline):
    model = BillItem
    extra = 0
    readonly_fields = ("description", "units", "unit_rate", "amount", "slab")


@admin.register(Bill)
class BillAdmin(admin.ModelAdmin):
    list_display = ("bill_number", "customer", "billing_period", "consumption", "total_amount", "amount_paid", "outstanding_balance", "status")
    list_filter = ("status", "billing_period")
    search_fields = ("bill_number", "customer__customer_code", "customer__full_name")
    inlines = [BillItemInline]
