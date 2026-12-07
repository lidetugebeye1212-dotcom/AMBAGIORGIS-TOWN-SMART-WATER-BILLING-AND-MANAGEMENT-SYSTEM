from decimal import Decimal
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import F, Q

from customers.models import Customer


class BillingPeriod(models.Model):
    """Configurable billing period (not hardcoded to monthly)."""

    code = models.CharField(max_length=32, unique=True, db_index=True)
    name = models.CharField(max_length=100)
    start_date = models.DateField()
    end_date = models.DateField()
    due_date = models.DateField()
    is_closed = models.BooleanField(default=False, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-start_date"]
        constraints = [
            models.CheckConstraint(
                condition=Q(end_date__gte=F("start_date")),
                name="billing_period_end_after_start",
            ),
            models.CheckConstraint(
                condition=Q(due_date__gte=F("end_date")),
                name="billing_period_due_after_end",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.code} ({self.name})"


class Tariff(models.Model):
    """Configurable water tariff per customer category and effective date range."""

    name = models.CharField(max_length=120)
    category = models.CharField(
        max_length=20,
        choices=Customer.Category.choices,
        db_index=True,
    )
    fixed_charge = models.DecimalField(
        max_digits=12, decimal_places=2, default=Decimal("0.00")
    )
    effective_from = models.DateField(db_index=True)
    effective_to = models.DateField(null=True, blank=True, db_index=True)
    is_active = models.BooleanField(default=True, db_index=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="created_tariffs",
        null=True,
        blank=True,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-effective_from", "category"]
        constraints = [
            models.CheckConstraint(
                condition=Q(fixed_charge__gte=0),
                name="tariff_fixed_charge_non_negative",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.name} ({self.get_category_display()})"

    def clean(self):
        super().clean()
        if self.effective_to and self.effective_to < self.effective_from:
            raise ValidationError("Effective end date cannot be earlier than effective start date.")
        if self.is_active:
            qs = Tariff.objects.filter(category=self.category, is_active=True)
            if self.pk:
                qs = qs.exclude(pk=self.pk)
            for other in qs:
                other_end = other.effective_to
                this_end = self.effective_to
                overlaps = (
                    (this_end is None or other.effective_from <= this_end)
                    and (other_end is None or self.effective_from <= other_end)
                )
                if overlaps:
                    raise ValidationError(
                        f"Active tariff overlaps with '{other.name}' ({other.effective_from} to {other.effective_to or 'ongoing'})."
                    )


class TariffSlab(models.Model):
    """Progressive consumption slab for a Tariff."""

    tariff = models.ForeignKey(Tariff, on_delete=models.CASCADE, related_name="slabs")
    min_units = models.DecimalField(max_digits=12, decimal_places=2)
    max_units = models.DecimalField(
        max_digits=12, decimal_places=2, null=True, blank=True
    )
    rate_per_unit = models.DecimalField(max_digits=12, decimal_places=2)
    order = models.PositiveIntegerField(default=1)

    class Meta:
        ordering = ["tariff", "order", "min_units"]
        constraints = [
            models.CheckConstraint(
                condition=Q(min_units__gte=0),
                name="slab_min_units_non_negative",
            ),
            models.CheckConstraint(
                condition=Q(rate_per_unit__gte=0),
                name="slab_rate_non_negative",
            ),
        ]

    def __str__(self) -> str:
        upper = f"{self.max_units}" if self.max_units is not None else "∞"
        return f"{self.tariff.name}: {self.min_units}-{upper} m3 @ {self.rate_per_unit} ETB"

    def clean(self):
        super().clean()
        if self.max_units is not None and self.max_units <= self.min_units:
            raise ValidationError("Slab max_units must be greater than min_units.")
        if self.tariff_id:
            others = TariffSlab.objects.filter(tariff_id=self.tariff_id)
            if self.pk:
                others = others.exclude(pk=self.pk)
            for other in others:
                this_max = self.max_units
                other_max = other.max_units
                overlaps = (
                    (this_max is None or other.min_units < this_max)
                    and (other_max is None or self.min_units < other_max)
                )
                if overlaps:
                    raise ValidationError(
                        f"Slab range {self.min_units}-{this_max or '∞'} overlaps with {other.min_units}-{other_max or '∞'}."
                    )


class Bill(models.Model):
    """Water utility bill generated from an approved meter reading."""

    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        ISSUED = "ISSUED", "Issued"
        PARTIALLY_PAID = "PARTIALLY_PAID", "Partially Paid"
        PAID = "PAID", "Paid"
        OVERDUE = "OVERDUE", "Overdue"
        CANCELLED = "CANCELLED", "Cancelled"

    bill_number = models.CharField(max_length=40, unique=True, db_index=True, blank=True)
    customer = models.ForeignKey(
        "customers.Customer",
        on_delete=models.PROTECT,
        related_name="bills",
    )
    meter = models.ForeignKey(
        "meters.WaterMeter",
        on_delete=models.PROTECT,
        related_name="bills",
    )
    meter_reading = models.OneToOneField(
        "meters.MeterReading",
        on_delete=models.PROTECT,
        related_name="bill",
    )
    billing_period = models.ForeignKey(
        BillingPeriod,
        on_delete=models.PROTECT,
        related_name="bills",
    )
    tariff = models.ForeignKey(
        Tariff,
        on_delete=models.PROTECT,
        related_name="bills",
    )
    consumption = models.DecimalField(max_digits=12, decimal_places=2)
    fixed_charge = models.DecimalField(max_digits=12, decimal_places=2)
    consumption_charge = models.DecimalField(max_digits=12, decimal_places=2)
    subtotal = models.DecimalField(max_digits=12, decimal_places=2)
    adjustment_amount = models.DecimalField(
        max_digits=12, decimal_places=2, default=Decimal("0.00")
    )
    adjustment_reason = models.TextField(blank=True)
    total_amount = models.DecimalField(max_digits=12, decimal_places=2)
    amount_paid = models.DecimalField(
        max_digits=12, decimal_places=2, default=Decimal("0.00")
    )
    outstanding_balance = models.DecimalField(max_digits=12, decimal_places=2)
    issue_date = models.DateField(null=True, blank=True, db_index=True)
    due_date = models.DateField(db_index=True)
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.DRAFT,
        db_index=True,
    )
    cancellation_reason = models.TextField(blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="created_bills",
    )
    issued_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="issued_bills",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["meter", "billing_period"],
                condition=~Q(status="CANCELLED"),
                name="uniq_non_cancelled_bill_per_meter_period",
            ),
            models.CheckConstraint(
                condition=Q(total_amount__gte=0),
                name="bill_total_non_negative",
            ),
            models.CheckConstraint(
                condition=Q(amount_paid__gte=0),
                name="bill_paid_non_negative",
            ),
            models.CheckConstraint(
                condition=Q(outstanding_balance__gte=0),
                name="bill_outstanding_non_negative",
            ),
        ]
        indexes = [
            models.Index(fields=["customer", "status"]),
            models.Index(fields=["billing_period", "status"]),
        ]

    def save(self, *args, **kwargs):
        creating = self.pk is None and not self.bill_number
        super().save(*args, **kwargs)
        if creating:
            self.bill_number = f"BILL-{self.billing_period.code}-{self.pk:06d}"
            Bill.objects.filter(pk=self.pk).update(bill_number=self.bill_number)

    def __str__(self) -> str:
        return f"{self.bill_number} - {self.customer.customer_code} ({self.total_amount} ETB)"


class BillItem(models.Model):
    """Snapshot of tariff breakdown on a Bill so future tariff edits never affect past bills."""

    bill = models.ForeignKey(Bill, on_delete=models.CASCADE, related_name="items")
    description = models.CharField(max_length=200)
    units = models.DecimalField(max_digits=12, decimal_places=2)
    unit_rate = models.DecimalField(max_digits=12, decimal_places=2)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    slab = models.ForeignKey(
        TariffSlab, on_delete=models.PROTECT, null=True, blank=True
    )

    def __str__(self) -> str:
        return f"{self.bill.bill_number}: {self.description} = {self.amount} ETB"
