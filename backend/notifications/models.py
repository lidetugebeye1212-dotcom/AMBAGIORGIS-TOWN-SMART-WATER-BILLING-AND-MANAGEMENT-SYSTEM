from django.conf import settings
from django.db import models


class Notification(models.Model):
    """Notification log with deduplication and delivery tracking."""

    class Type(models.TextChoices):
        BILL_ISSUED = "BILL_ISSUED", "New Bill Issued"
        DUE_REMINDER = "DUE_REMINDER", "Upcoming Due Date"
        OVERDUE = "OVERDUE", "Overdue Bill"
        PAYMENT_VERIFIED = "PAYMENT_VERIFIED", "Payment Verified"
        PAYMENT_REJECTED = "PAYMENT_REJECTED", "Payment Rejected"
        COMPLAINT_UPDATED = "COMPLAINT_UPDATED", "Complaint Status Updated"
        ANNOUNCEMENT = "ANNOUNCEMENT", "Water Office Announcement"

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        SENT = "SENT", "Sent"
        FAILED = "FAILED", "Failed"
        SKIPPED_UNVERIFIED = "SKIPPED_UNVERIFIED", "Skipped (No Verified Telegram)"

    customer = models.ForeignKey(
        "customers.Customer",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="notifications",
    )
    notification_type = models.CharField(
        max_length=32, choices=Type.choices, db_index=True
    )
    title = models.CharField(max_length=150)
    message = models.TextField()
    dedup_key = models.CharField(
        max_length=128, unique=True, null=True, blank=True, db_index=True
    )
    status = models.CharField(
        max_length=24,
        choices=Status.choices,
        default=Status.PENDING,
        db_index=True,
    )
    sent_at = models.DateTimeField(null=True, blank=True)
    error_message = models.TextField(blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_notifications",
    )
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["customer", "notification_type"]),
        ]

    def __str__(self) -> str:
        target = self.customer.customer_code if self.customer else "Broadcast"
        return f"[{self.notification_type}] {target}: {self.title} ({self.status})"
