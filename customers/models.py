from django.conf import settings
from django.db import models


class Customer(models.Model):
    """Water utility customer account."""

    class Category(models.TextChoices):
        RESIDENTIAL = "RESIDENTIAL", "Residential"
        COMMERCIAL = "COMMERCIAL", "Commercial"
        INSTITUTIONAL = "INSTITUTIONAL", "Institutional"

    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", "Active"
        INACTIVE = "INACTIVE", "Inactive"
        SUSPENDED = "SUSPENDED", "Suspended"

    customer_code = models.CharField(max_length=32, unique=True, db_index=True, blank=True)
    full_name = models.CharField(max_length=150, db_index=True)
    phone_number = models.CharField(max_length=20, db_index=True)
    address = models.CharField(max_length=255)
    kebele = models.CharField(max_length=50, blank=True)
    category = models.CharField(
        max_length=20,
        choices=Category.choices,
        default=Category.RESIDENTIAL,
        db_index=True,
    )
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.ACTIVE,
        db_index=True,
    )
    assigned_reader = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assigned_customers",
    )
    registration_date = models.DateField(auto_now_add=True)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["customer_code"]
        indexes = [
            models.Index(fields=["category", "status"]),
            models.Index(fields=["full_name", "phone_number"]),
        ]

    def save(self, *args, **kwargs):
        creating = self.pk is None and not self.customer_code
        super().save(*args, **kwargs)
        if creating:
            self.customer_code = f"ATW-{self.pk:05d}"
            Customer.objects.filter(pk=self.pk).update(customer_code=self.customer_code)

    def __str__(self) -> str:
        return f"{self.customer_code} - {self.full_name}"

    @property
    def is_telegram_linked(self) -> bool:
        return hasattr(self, "telegram_account") and self.telegram_account.is_verified
