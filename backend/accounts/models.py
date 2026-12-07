from decimal import Decimal
from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    """Custom user model supporting Water Office RBAC roles."""

    class Role(models.TextChoices):
        SUPER_ADMIN = "SUPER_ADMIN", "Super Administrator"
        BILLING_OFFICER = "BILLING_OFFICER", "Billing Officer"
        METER_READER = "METER_READER", "Meter Reader"
        PAYMENT_OFFICER = "PAYMENT_OFFICER", "Payment Officer"

    role = models.CharField(
        max_length=32,
        choices=Role.choices,
        default=Role.METER_READER,
        db_index=True,
    )
    phone_number = models.CharField(max_length=20, blank=True)
    employee_id = models.CharField(max_length=32, unique=True, null=True, blank=True)

    class Meta:
        ordering = ["username"]
        indexes = [
            models.Index(fields=["role", "is_active"]),
        ]

    def __str__(self) -> str:
        return f"{self.get_full_name() or self.username} ({self.get_role_display()})"

    @property
    def is_super_admin(self) -> bool:
        return self.is_superuser or self.role == self.Role.SUPER_ADMIN

    @property
    def is_billing_officer(self) -> bool:
        return self.role == self.Role.BILLING_OFFICER

    @property
    def is_meter_reader(self) -> bool:
        return self.role == self.Role.METER_READER

    @property
    def is_payment_officer(self) -> bool:
        return self.role == self.Role.PAYMENT_OFFICER

    def can_manage_tariffs(self) -> bool:
        if self.is_super_admin:
            return True
        if self.is_billing_officer:
            return SystemSetting.get_solo().billing_officer_manage_tariffs
        return False

    def can_approve_readings(self) -> bool:
        if self.is_super_admin or self.is_billing_officer:
            return True
        if self.is_meter_reader:
            return SystemSetting.get_solo().allow_reader_self_approval
        return False


class SystemSetting(models.Model):
    """Configurable office policies until confirmed with Ambagiorgis Town Water Office."""

    office_name = models.CharField(
        max_length=150, default="Ambagiorgis Town Water Office"
    )
    allow_partial_payments = models.BooleanField(default=True)
    allow_reader_self_approval = models.BooleanField(default=False)
    billing_officer_manage_tariffs = models.BooleanField(default=False)
    allow_multi_customer_telegram = models.BooleanField(default=False)
    suspicious_consumption_multiplier = models.DecimalField(
        max_digits=5, decimal_places=2, default=Decimal("3.00")
    )
    otp_expiry_minutes = models.PositiveIntegerField(default=15)
    default_due_days = models.PositiveIntegerField(default=15)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "System Setting"
        verbose_name_plural = "System Settings"

    def __str__(self) -> str:
        return f"Settings ({self.office_name})"

    @classmethod
    def get_solo(cls) -> "SystemSetting":
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj
