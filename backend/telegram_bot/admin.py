from django.contrib import admin
from .models import TelegramAccount, TelegramLinkingOTP


@admin.register(TelegramAccount)
class TelegramAccountAdmin(admin.ModelAdmin):
    list_display = ("customer", "telegram_user_id", "telegram_username", "language", "is_verified", "linked_at")
    list_filter = ("is_verified", "language")
    search_fields = ("customer__customer_code", "customer__full_name", "telegram_username")


@admin.register(TelegramLinkingOTP)
class TelegramLinkingOTPAdmin(admin.ModelAdmin):
    list_display = ("customer", "expires_at", "used_at", "created_by", "created_at")
    readonly_fields = ("otp_hash",)
