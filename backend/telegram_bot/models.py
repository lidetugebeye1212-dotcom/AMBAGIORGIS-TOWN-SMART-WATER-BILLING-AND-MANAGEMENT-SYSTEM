from django.conf import settings
from django.db import models


class TelegramAccount(models.Model):
    """Verified link between a Telegram user and a Customer record."""

    class Language(models.TextChoices):
        ENGLISH = "en", "English"
        AMHARIC = "am", "Amharic"

    customer = models.OneToOneField(
        "customers.Customer",
        on_delete=models.PROTECT,
        related_name="telegram_account",
    )
    telegram_user_id = models.BigIntegerField(unique=True, db_index=True)
    telegram_username = models.CharField(max_length=64, blank=True)
    language = models.CharField(
        max_length=10, choices=Language.choices, default=Language.ENGLISH
    )
    is_verified = models.BooleanField(default=True, db_index=True)
    linked_at = models.DateTimeField(auto_now_add=True)

    def __str__(self) -> str:
        return f"{self.customer.customer_code} <-> tg:{self.telegram_user_id}"


class TelegramLinkingOTP(models.Model):
    """Short-lived, hashed OTP for securely linking a Telegram account."""

    customer = models.ForeignKey(
        "customers.Customer",
        on_delete=models.CASCADE,
        related_name="telegram_otps",
    )
    otp_hash = models.CharField(max_length=128)
    expires_at = models.DateTimeField(db_index=True)
    used_at = models.DateTimeField(null=True, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="generated_telegram_otps",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"OTP for {self.customer.customer_code} (expires {self.expires_at:%Y-%m-%d %H:%M})"


class TelegramLanguagePreference(models.Model):
    """Stores a Telegram user's language before customer linking."""

    telegram_user_id = models.BigIntegerField(unique=True, db_index=True)
    language = models.CharField(
        max_length=10,
        choices=TelegramAccount.Language.choices,
        default=TelegramAccount.Language.ENGLISH,
    )
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Telegram user {self.telegram_user_id}: {self.language}"

