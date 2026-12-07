from datetime import date
from decimal import Decimal
from django.core.management.base import BaseCommand

from accounts.models import User
from billing.models import BillingPeriod, Tariff, TariffSlab
from customers.models import Customer
from meters.models import WaterMeter


class Command(BaseCommand):
    help = "Seed FICTIONAL sample data for local development and demonstration only."

    def handle(self, *args, **options):
        admin, _ = User.objects.get_or_create(
            username="admin",
            defaults={
                "role": User.Role.SUPER_ADMIN,
                "is_staff": True,
                "is_superuser": True,
                "first_name": "System",
                "last_name": "Administrator",
            },
        )
        if not admin.has_usable_password():
            admin.set_password("Admin@12345")
            admin.save()

        reader, _ = User.objects.get_or_create(
            username="reader1",
            defaults={"role": User.Role.METER_READER, "first_name": "Dawit", "last_name": "Tadesse"},
        )
        reader.set_password("Reader@12345")
        reader.save()

        billing_user, _ = User.objects.get_or_create(
            username="billing1",
            defaults={"role": User.Role.BILLING_OFFICER, "first_name": "Selam", "last_name": "Bekele"},
        )
        billing_user.set_password("Billing@12345")
        billing_user.save()

        payment_user, _ = User.objects.get_or_create(
            username="payment1",
            defaults={"role": User.Role.PAYMENT_OFFICER, "first_name": "Yonas", "last_name": "Alemu"},
        )
        payment_user.set_password("Payment@12345")
        payment_user.save()

        # FICTIONAL sample customers
        c1, _ = Customer.objects.get_or_create(
            phone_number="+251911111111",
            defaults={
                "full_name": "Fictional Customer One",
                "address": "Kebele 01, Ambagiorgis",
                "kebele": "01",
                "category": Customer.Category.RESIDENTIAL,
                "assigned_reader": reader,
            },
        )
        WaterMeter.objects.get_or_create(
            meter_number="FICT-MTR-001",
            defaults={
                "customer": c1,
                "installation_date": date(2026, 1, 1),
                "initial_reading": Decimal("0.00"),
            },
        )

        BillingPeriod.objects.get_or_create(
            code="2026-12",
            defaults={
                "name": "December 2026 (Sample)",
                "start_date": date(2026, 12, 1),
                "end_date": date(2026, 12, 31),
                "due_date": date(2027, 1, 15),
            },
        )

        # FICTIONAL illustrative tariff (NOT official Ambagiorgis Town rates)
        tariff, created = Tariff.objects.get_or_create(
            name="Sample Residential Tariff (Fictional)",
            category=Customer.Category.RESIDENTIAL,
            effective_from=date(2026, 1, 1),
            defaults={"fixed_charge": Decimal("20.00"), "is_active": True, "created_by": admin},
        )
        if created:
            TariffSlab.objects.create(tariff=tariff, min_units=Decimal("0"), max_units=Decimal("5"), rate_per_unit=Decimal("8.00"), order=1)
            TariffSlab.objects.create(tariff=tariff, min_units=Decimal("5"), max_units=Decimal("10"), rate_per_unit=Decimal("10.00"), order=2)
            TariffSlab.objects.create(tariff=tariff, min_units=Decimal("10"), max_units=None, rate_per_unit=Decimal("12.00"), order=3)

        self.stdout.write(self.style.SUCCESS("FICTIONAL sample data seeded successfully."))
