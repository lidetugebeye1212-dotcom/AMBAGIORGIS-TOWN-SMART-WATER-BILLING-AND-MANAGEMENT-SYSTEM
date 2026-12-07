from decimal import Decimal
from django.conf import settings
from django.db import models
from django.db.models import Q


class WaterMeter(models.Model):
    """Physical water meter assigned to a customer."""

    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", "Active"
        INACTIVE = "INACTIVE", "Inactive"
        REPLACED = "REPLACED", "Replaced"
        DAMAGED = "DAMAGED", "Damaged"

    meter_number = models.CharField(max_length=50, unique=True, db_index=True)
    customer = models.ForeignKey(
        "customers.Customer",
        on_delete=models.PROTECT,
        related_name="meters",
    )
    installation_date = models.DateField()
    initial_reading = models.DecimalField(
        max_digits=12, decimal_places=2, default=Decimal("0.00")
    )
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.ACTIVE,
        db_index=True,
    )
    serial_number = models.CharField(max_length=64, blank=True)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["meter_number"]
        constraints = [
            models.CheckConstraint(
                condition=Q(initial_reading__gte=0),
                name="meter_initial_reading_non_negative",
            )
        ]

    def __str__(self) -> str:
        return f"{self.meter_number} ({self.customer.customer_code})"

    def get_previous_reading_value(self) -> Decimal:
        latest = (
            self.readings.filter(status=MeterReading.Status.APPROVED)
            .order_by("-reading_date", "-id")
            .first()
        )
        return latest.current_reading if latest else self.initial_reading


class MeterReplacementHistory(models.Model):
    """Preserves full meter history whenever a meter is replaced."""

    customer = models.ForeignKey(
        "customers.Customer",
        on_delete=models.PROTECT,
        related_name="meter_replacements",
    )
    old_meter = models.ForeignKey(
        WaterMeter,
        on_delete=models.PROTECT,
        related_name="replaced_by_records",
    )
    new_meter = models.ForeignKey(
        WaterMeter,
        on_delete=models.PROTECT,
        related_name="replaces_records",
    )
    replacement_date = models.DateField()
    old_meter_final_reading = models.DecimalField(max_digits=12, decimal_places=2)
    new_meter_initial_reading = models.DecimalField(
        max_digits=12, decimal_places=2, default=Decimal("0.00")
    )
    reason = models.TextField()
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="recorded_replacements",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-replacement_date", "-id"]
        verbose_name_plural = "Meter replacement histories"

    def __str__(self) -> str:
        return f"{self.old_meter.meter_number} -> {self.new_meter.meter_number} ({self.replacement_date})"


class MeterReading(models.Model):
    """Meter reading submission and approval record."""

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        APPROVED = "APPROVED", "Approved"
        REJECTED = "REJECTED", "Rejected"

    meter = models.ForeignKey(
        WaterMeter,
        on_delete=models.PROTECT,
        related_name="readings",
    )
    billing_period = models.ForeignKey(
        "billing.BillingPeriod",
        on_delete=models.PROTECT,
        related_name="readings",
    )
    reading_date = models.DateField(db_index=True)
    previous_reading = models.DecimalField(max_digits=12, decimal_places=2)
    current_reading = models.DecimalField(max_digits=12, decimal_places=2)
    consumption = models.DecimalField(max_digits=12, decimal_places=2)
    is_reset_or_replacement = models.BooleanField(default=False)
    is_suspicious = models.BooleanField(default=False, db_index=True)
    suspicious_reason = models.CharField(max_length=255, blank=True)
    photo = models.ImageField(
        upload_to="meter_readings/%Y/%m/", null=True, blank=True
    )
    remarks = models.TextField(blank=True)
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
        db_index=True,
    )
    submitted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="submitted_readings",
    )
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="approved_readings",
    )
    approved_at = models.DateTimeField(null=True, blank=True)
    rejection_reason = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-reading_date", "-id"]
        constraints = [
            models.CheckConstraint(
                condition=Q(current_reading__gte=0),
                name="reading_current_non_negative",
            ),
            models.CheckConstraint(
                condition=Q(consumption__gte=0),
                name="reading_consumption_non_negative",
            ),
            models.UniqueConstraint(
                fields=["meter", "billing_period"],
                condition=Q(status__in=["PENDING", "APPROVED"]),
                name="uniq_active_reading_per_meter_period",
            ),
        ]
        indexes = [
            models.Index(fields=["status", "billing_period"]),
        ]

    def __str__(self) -> str:
        return f"{self.meter.meter_number} | {self.billing_period.code} | {self.consumption} m3 ({self.status})"
