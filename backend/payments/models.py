from decimal import Decimal
from django.conf import settings
from django.db import models
from django.db.models import F, Q


class BankTransaction(models.Model):
    """Bank payment record verified by authorized staff."""

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending Verification"
        VERIFIED = "VERIFIED", "Verified"
        REJECTED = "REJECTED", "Rejected"
        REVERSED = "REVERSED", "Reversed"

    customer = models.ForeignKey(
        "customers.Customer",
        on_delete=models.PROTECT,
        related_name="bank_transactions",
    )
    bank_name = models.CharField(max_length=100)
    transaction_reference = models.CharField(max_length=100, unique=True, db_index=True)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    allocated_amount = models.DecimalField(
        max_digits=12, decimal_places=2, default=Decimal("0.00")
    )
    transaction_date = models.DateField(db_index=True)
    submission_date = models.DateTimeField(auto_now_add=True)
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
        db_index=True,
    )
    verified_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="verified_transactions",
    )
    verified_at = models.DateTimeField(null=True, blank=True)
    rejection_reason = models.TextField(blank=True)
    reconciled = models.BooleanField(default=False, db_index=True)
    reconciled_at = models.DateTimeField(null=True, blank=True)
    reconciled_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="reconciled_transactions",
    )
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="recorded_transactions",
    )
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-transaction_date", "-id"]
        constraints = [
            models.CheckConstraint(
                condition=Q(amount__gt=0),
                name="bank_tx_amount_positive",
            ),
            models.CheckConstraint(
                condition=Q(allocated_amount__gte=0) & Q(allocated_amount__lte=F("amount")),
                name="bank_tx_allocated_within_amount",
            ),
        ]
        indexes = [
            models.Index(fields=["customer", "status"]),
            models.Index(fields=["bank_name", "transaction_date"]),
        ]

    def __str__(self) -> str:
        return f"{self.bank_name} #{self.transaction_reference} - {self.amount} ETB ({self.status})"

    @property
    def unallocated_amount(self) -> Decimal:
        return self.amount - self.allocated_amount


class PaymentAllocation(models.Model):
    """Links a verified BankTransaction to one or more Bills."""

    receipt_number = models.CharField(max_length=40, unique=True, db_index=True, blank=True)
    transaction = models.ForeignKey(
        BankTransaction,
        on_delete=models.PROTECT,
        related_name="allocations",
    )
    bill = models.ForeignKey(
        "billing.Bill",
        on_delete=models.PROTECT,
        related_name="payment_allocations",
    )
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    allocated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="payment_allocations",
    )
    allocated_at = models.DateTimeField(auto_now_add=True)
    is_reversed = models.BooleanField(default=False, db_index=True)
    reversed_at = models.DateTimeField(null=True, blank=True)
    reversed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="reversed_allocations",
    )
    reversal_reason = models.TextField(blank=True)

    class Meta:
        ordering = ["-allocated_at"]
        constraints = [
            models.CheckConstraint(
                condition=Q(amount__gt=0),
                name="allocation_amount_positive",
            ),
        ]

    def save(self, *args, **kwargs):
        creating = self.pk is None and not self.receipt_number
        super().save(*args, **kwargs)
        if creating:
            self.receipt_number = f"RCPT-{self.pk:06d}"
            PaymentAllocation.objects.filter(pk=self.pk).update(receipt_number=self.receipt_number)

    def __str__(self) -> str:
        return f"{self.receipt_number}: {self.amount} ETB -> {self.bill.bill_number}"
