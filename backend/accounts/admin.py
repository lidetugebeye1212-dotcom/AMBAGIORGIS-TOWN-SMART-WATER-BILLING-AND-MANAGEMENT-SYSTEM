from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from .models import SystemSetting, User


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    list_display = ("username", "email", "first_name", "last_name", "role", "employee_id", "is_active")
    list_filter = ("role", "is_active", "is_staff")
    fieldsets = BaseUserAdmin.fieldsets + (
        ("Water Office Role & Details", {"fields": ("role", "phone_number", "employee_id")}),
    )
    add_fieldsets = BaseUserAdmin.add_fieldsets + (
        ("Water Office Role & Details", {"fields": ("role", "phone_number", "employee_id")}),
    )


@admin.register(SystemSetting)
class SystemSettingAdmin(admin.ModelAdmin):
    list_display = (
        "office_name",
        "allow_partial_payments",
        "allow_reader_self_approval",
        "billing_officer_manage_tariffs",
        "allow_multi_customer_telegram",
        "otp_expiry_minutes",
    )

    def has_add_permission(self, request):
        return not SystemSetting.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False
