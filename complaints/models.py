from django.conf import settings
from django.db import models


class Complaint(models.Model):
    """Customer complaint submitted via Telegram or Web Dashboard."""

    class Category(models.TextChoices):
        INCORRECT_BILL = "INCORRECT_BILL", "Incorrect Bill"
        WATER_INTERRUPTION = "WATER_INTERRUPTION", "Water Interruption"
        METER_PROBLEM = "METER_PROBLEM", "Meter Problem"
        PAYMENT_NOT_REFLECTED = "PAYMENT_NOT_REFLECTED", "Payment Not Reflected"
        LEAKAGE = "LEAKAGE", "Leakage"
        OTHER = "OTHER", "Other"

    class Status(models.TextChoices):
        SUBMITTED = "SUBMITTED", "Submitted"
        ASSIGNED = "ASSIGNED", "Assigned"
        IN_PROGRESS = "IN_PROGRESS", "In Progress"
        RESOLVED = "RESOLVED", "Resolved"
        REJECTED = "REJECTED", "Rejected"

    complaint_number = models.CharField(max_length=40, unique=True, db_index=True, blank=True)
    customer = models.ForeignKey(
        "customers.Customer",
        on_delete=models.PROTECT,
        related_name="complaints",
    )
    category = models.CharField(
        max_length=32,
        choices=Category.choices,
        default=Category.OTHER,
        db_index=True,
    )
    description = models.TextField()
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.SUBMITTED,
        db_index=True,
    )
    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assigned_complaints",
    )
    resolution_notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["customer", "status"]),
            models.Index(fields=["category", "status"]),
        ]

    def save(self, *args, **kwargs):
        creating = self.pk is None and not self.complaint_number
        super().save(*args, **kwargs)
        if creating:
            self.complaint_number = f"CMP-{self.pk:06d}"
            Complaint.objects.filter(pk=self.pk).update(complaint_number=self.complaint_number)

    def __str__(self) -> str:
        return f"{self.complaint_number} ({self.get_category_display()} - {self.status})"
