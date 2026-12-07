from datetime import date, timedelta
from decimal import Decimal
from django.core.exceptions import PermissionDenied, ValidationError
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import SystemSetting, User
from audit.models import AuditLog
from billing.models import Bill, BillingPeriod, Tariff, TariffSlab
from billing.services import (
    adjust_bill,
    calculate_progressive_charge,
    cancel_bill,
    generate_bill_from_reading,
    issue_bill,
)
from complaints.models import Complaint
from complaints.services import submit_complaint, update_complaint
from customers.models import Customer
from meters.models import MeterReading, MeterReplacementHistory, WaterMeter
from meters.services import (
    approve_meter_reading,
    replace_water_meter,
    submit_meter_reading,
)
from notifications.models import Notification
from notifications.services import queue_customer_notification
from payments.models import BankTransaction
from payments.services import (
    allocate_payment_to_bill,
    record_bank_transaction,
    reverse_bank_transaction,
    verify_bank_transaction,
)
from telegram_bot.models import TelegramLinkingOTP
from telegram_bot.services import (
    generate_linking_otp,
    get_customer_by_telegram_id,
    get_latest_bill_for_customer,
    verify_and_link_telegram,
)


class WaterBillingSystemTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_user(
            username="admin1", password="Password123!", role=User.Role.SUPER_ADMIN
        )
        self.billing_officer = User.objects.create_user(
            username="billing1", password="Password123!", role=User.Role.BILLING_OFFICER
        )
        self.reader1 = User.objects.create_user(
            username="reader1", password="Password123!", role=User.Role.METER_READER
        )
        self.reader2 = User.objects.create_user(
            username="reader2", password="Password123!", role=User.Role.METER_READER
        )
        self.payment_officer = User.objects.create_user(
            username="payment1", password="Password123!", role=User.Role.PAYMENT_OFFICER
        )

        self.customer1 = Customer.objects.create(
            full_name="Abebe Bikila",
            phone_number="+251911000001",
            address="Kebele 01, Ambagiorgis",
            category=Customer.Category.RESIDENTIAL,
            assigned_reader=self.reader1,
        )
        self.customer2 = Customer.objects.create(
            full_name="Tigist Hailu",
            phone_number="+251911000002",
            address="Kebele 02, Ambagiorgis",
            category=Customer.Category.COMMERCIAL,
            assigned_reader=self.reader2,
        )

        self.meter1 = WaterMeter.objects.create(
            meter_number="MTR-1001",
            customer=self.customer1,
            installation_date=date(2026, 1, 1),
            initial_reading=Decimal("10.00"),
        )
        self.meter2 = WaterMeter.objects.create(
            meter_number="MTR-2001",
            customer=self.customer2,
            installation_date=date(2026, 1, 1),
            initial_reading=Decimal("0.00"),
        )

        self.period1 = BillingPeriod.objects.create(
            code="2026-11",
            name="November 2026",
            start_date=date(2026, 11, 1),
            end_date=date(2026, 11, 30),
            due_date=date(2026, 12, 15),
        )
        self.period2 = BillingPeriod.objects.create(
            code="2026-12",
            name="December 2026",
            start_date=date(2026, 12, 1),
            end_date=date(2026, 12, 31),
            due_date=date(2027, 1, 15),
        )

        # Sample configurable tariff (illustrative test values only)
        self.tariff_res = Tariff.objects.create(
            name="Test Residential Tariff",
            category=Customer.Category.RESIDENTIAL,
            fixed_charge=Decimal("20.00"),
            effective_from=date(2026, 1, 1),
            is_active=True,
            created_by=self.admin,
        )
        TariffSlab.objects.create(
            tariff=self.tariff_res, min_units=Decimal("0"), max_units=Decimal("5"), rate_per_unit=Decimal("8.00"), order=1
        )
        TariffSlab.objects.create(
            tariff=self.tariff_res, min_units=Decimal("5"), max_units=Decimal("10"), rate_per_unit=Decimal("10.00"), order=2
        )
        TariffSlab.objects.create(
            tariff=self.tariff_res, min_units=Decimal("10"), max_units=None, rate_per_unit=Decimal("12.00"), order=3
        )

    def test_rbac_and_customer_isolation_in_views(self):
        client = Client()
        # Unauthenticated redirects to login
        resp = client.get(reverse("customers:list"))
        self.assertEqual(resp.status_code, 302)

        # Meter reader1 sees only customer1, not customer2
        client.force_login(self.reader1)
        resp = client.get(reverse("customers:list"))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, self.customer1.customer_code)
        self.assertNotContains(resp, self.customer2.customer_code)

        # Meter reader cannot access staff management or audit logs
        self.assertEqual(client.get(reverse("accounts:staff_list")).status_code, 403)
        self.assertEqual(client.get(reverse("audit:list")).status_code, 403)

        # Payment officer cannot create customers
        client.force_login(self.payment_officer)
        self.assertEqual(client.get(reverse("customers:add")).status_code, 403)

    def test_meter_reading_validation_and_approval(self):
        # Negative reading rejected
        with self.assertRaises(ValidationError):
            submit_meter_reading(
                meter=self.meter1,
                billing_period=self.period1,
                reading_date=date(2026, 11, 28),
                current_reading=Decimal("-5.00"),
                submitted_by=self.reader1,
            )

        # Lower than previous reading (10.00) rejected without reset flag
        with self.assertRaises(ValidationError):
            submit_meter_reading(
                meter=self.meter1,
                billing_period=self.period1,
                reading_date=date(2026, 11, 28),
                current_reading=Decimal("8.00"),
                submitted_by=self.reader1,
            )

        # Valid submission: 10.00 -> 22.00 = 12.00 m3
        reading = submit_meter_reading(
            meter=self.meter1,
            billing_period=self.period1,
            reading_date=date(2026, 11, 28),
            current_reading=Decimal("22.00"),
            submitted_by=self.reader1,
        )
        self.assertEqual(reading.consumption, Decimal("12.00"))
        self.assertEqual(reading.status, MeterReading.Status.PENDING)

        # Duplicate reading for same meter & period rejected
        with self.assertRaises(ValidationError):
            submit_meter_reading(
                meter=self.meter1,
                billing_period=self.period1,
                reading_date=date(2026, 11, 29),
                current_reading=Decimal("25.00"),
                submitted_by=self.reader1,
            )

        # Meter reader cannot self-approve by default
        with self.assertRaises(PermissionDenied):
            approve_meter_reading(reading=reading, approver=self.reader1)

        # Billing officer can approve
        approve_meter_reading(reading=reading, approver=self.billing_officer)
        reading.refresh_from_db()
        self.assertEqual(reading.status, MeterReading.Status.APPROVED)

    def test_suspicious_consumption_flagging(self):
        r1 = submit_meter_reading(
            meter=self.meter1,
            billing_period=self.period1,
            reading_date=date(2026, 11, 28),
            current_reading=Decimal("15.00"),  # 5 m3
            submitted_by=self.reader1,
        )
        approve_meter_reading(reading=r1, approver=self.billing_officer)

        # Next period: 50 m3 > 3x average (5 m3) -> flagged suspicious
        r2 = submit_meter_reading(
            meter=self.meter1,
            billing_period=self.period2,
            reading_date=date(2026, 12, 28),
            current_reading=Decimal("65.00"),
            submitted_by=self.reader1,
        )
        self.assertTrue(r2.is_suspicious)

    def test_progressive_tariff_and_bill_generation(self):
        # 12 m3: 5*8 + 5*10 + 2*12 = 40 + 50 + 24 = 114.00 + 20.00 fixed = 134.00
        charge, items = calculate_progressive_charge(self.tariff_res, Decimal("12.00"))
        self.assertEqual(charge, Decimal("114.00"))
        self.assertEqual(len(items), 3)

        reading = submit_meter_reading(
            meter=self.meter1,
            billing_period=self.period1,
            reading_date=date(2026, 11, 28),
            current_reading=Decimal("22.00"),
            submitted_by=self.reader1,
        )
        # Cannot generate bill before reading approval
        with self.assertRaises(ValidationError):
            generate_bill_from_reading(reading=reading, created_by=self.billing_officer)

        approve_meter_reading(reading=reading, approver=self.billing_officer)
        bill = generate_bill_from_reading(reading=reading, created_by=self.billing_officer)
        self.assertEqual(bill.total_amount, Decimal("134.00"))
        self.assertEqual(bill.outstanding_balance, Decimal("134.00"))
        self.assertEqual(bill.status, Bill.Status.DRAFT)

        # Duplicate bill prevention
        with self.assertRaises(ValidationError):
            generate_bill_from_reading(reading=reading, created_by=self.billing_officer)

        issue_bill(bill=bill, issuer=self.billing_officer)
        bill.refresh_from_db()
        self.assertEqual(bill.status, Bill.Status.ISSUED)

        # Overlapping active tariff rejected
        overlapping = Tariff(
            name="Overlap",
            category=Customer.Category.RESIDENTIAL,
            fixed_charge=Decimal("10.00"),
            effective_from=date(2026, 6, 1),
            is_active=True,
        )
        with self.assertRaises(ValidationError):
            overlapping.full_clean()

    def test_payment_verification_partial_allocation_and_reversal(self):
        reading = submit_meter_reading(
            meter=self.meter1,
            billing_period=self.period1,
            reading_date=date(2026, 11, 28),
            current_reading=Decimal("22.00"),
            submitted_by=self.reader1,
        )
        approve_meter_reading(reading=reading, approver=self.billing_officer)
        bill = generate_bill_from_reading(reading=reading, created_by=self.billing_officer)
        issue_bill(bill=bill, issuer=self.billing_officer)  # 134.00 ETB

        tx1 = record_bank_transaction(
            customer=self.customer1,
            bank_name="Commercial Bank of Ethiopia",
            transaction_reference="CBE-998877",
            amount=Decimal("100.00"),
            transaction_date=date(2026, 12, 1),
            recorded_by=self.payment_officer,
        )
        # Duplicate reference rejected
        with self.assertRaises(ValidationError):
            record_bank_transaction(
                customer=self.customer1,
                bank_name="CBE",
                transaction_reference="CBE-998877",
                amount=Decimal("50.00"),
                transaction_date=date(2026, 12, 1),
                recorded_by=self.payment_officer,
            )

        # Cannot allocate before verification
        with self.assertRaises(ValidationError):
            allocate_payment_to_bill(
                tx=tx1, bill=bill, amount=Decimal("100.00"), actor=self.payment_officer
            )

        verify_bank_transaction(tx=tx1, verifier=self.payment_officer)
        alloc1 = allocate_payment_to_bill(
            tx=tx1, bill=bill, amount=Decimal("100.00"), actor=self.payment_officer
        )
        bill.refresh_from_db()
        self.assertEqual(bill.amount_paid, Decimal("100.00"))
        self.assertEqual(bill.outstanding_balance, Decimal("34.00"))
        self.assertEqual(bill.status, Bill.Status.PARTIALLY_PAID)

        # Second payment completes the bill
        tx2 = record_bank_transaction(
            customer=self.customer1,
            bank_name="Amhara Bank",
            transaction_reference="AMB-112233",
            amount=Decimal("50.00"),
            transaction_date=date(2026, 12, 2),
            recorded_by=self.payment_officer,
        )
        verify_bank_transaction(tx=tx2, verifier=self.payment_officer)

        # Over-allocation (> bill outstanding 34.00) rejected
        with self.assertRaises(ValidationError):
            allocate_payment_to_bill(
                tx=tx2, bill=bill, amount=Decimal("50.00"), actor=self.payment_officer
            )

        allocate_payment_to_bill(
            tx=tx2, bill=bill, amount=Decimal("34.00"), actor=self.payment_officer
        )
        bill.refresh_from_db()
        self.assertEqual(bill.outstanding_balance, Decimal("0.00"))
        self.assertEqual(bill.status, Bill.Status.PAID)

        # Reversing tx2 restores 34.00 balance
        reverse_bank_transaction(tx=tx2, actor=self.payment_officer, reason="Bank reversed entry")
        bill.refresh_from_db()
        self.assertEqual(bill.outstanding_balance, Decimal("34.00"))
        self.assertEqual(bill.status, Bill.Status.PARTIALLY_PAID)

    def test_meter_replacement_preserves_history(self):
        history = replace_water_meter(
            old_meter=self.meter1,
            new_meter_number="MTR-1002",
            replacement_date=date(2026, 12, 1),
            old_meter_final_reading=Decimal("25.00"),
            new_meter_initial_reading=Decimal("0.00"),
            reason="Meter damaged by frost",
            recorded_by=self.billing_officer,
        )
        self.meter1.refresh_from_db()
        self.assertEqual(self.meter1.status, WaterMeter.Status.REPLACED)
        self.assertEqual(history.new_meter.status, WaterMeter.Status.ACTIVE)
        self.assertEqual(MeterReplacementHistory.objects.count(), 1)

    def test_telegram_linking_isolation_complaints_and_notifications(self):
        # Unlinked customer notification is skipped (never sent to unverified Telegram)
        notif_skipped = queue_customer_notification(
            customer=self.customer1,
            notification_type=Notification.Type.ANNOUNCEMENT,
            title="Test",
            message="Hello",
            dedup_key="test:unverified:1",
        )
        self.assertEqual(notif_skipped.status, Notification.Status.SKIPPED_UNVERIFIED)

        # Generate OTP and link customer1 to tg_user 9001
        otp = generate_linking_otp(customer=self.customer1, actor=self.billing_officer)

        # Wrong OTP fails
        with self.assertRaises(ValidationError):
            verify_and_link_telegram(
                telegram_user_id=9001,
                telegram_username="abebe_tg",
                customer_code=self.customer1.customer_code,
                otp_code="000000",
            )

        account = verify_and_link_telegram(
            telegram_user_id=9001,
            telegram_username="abebe_tg",
            customer_code=self.customer1.customer_code,
            otp_code=otp,
        )
        self.assertTrue(account.is_verified)

        # Same Telegram user cannot link to customer2 when policy is 1-to-1
        otp2 = generate_linking_otp(customer=self.customer2, actor=self.billing_officer)
        with self.assertRaises(ValidationError):
            verify_and_link_telegram(
                telegram_user_id=9001,
                telegram_username="abebe_tg",
                customer_code=self.customer2.customer_code,
                otp_code=otp2,
            )

        # Data isolation check
        self.assertEqual(get_customer_by_telegram_id(9001), self.customer1)
        self.assertIsNone(get_customer_by_telegram_id(9999))

        # Deduplicated notification for verified customer
        n1 = queue_customer_notification(
            customer=self.customer1,
            notification_type=Notification.Type.ANNOUNCEMENT,
            title="Maintenance",
            message="Scheduled maintenance",
            dedup_key="maint:2026-12",
        )
        n2 = queue_customer_notification(
            customer=self.customer1,
            notification_type=Notification.Type.ANNOUNCEMENT,
            title="Maintenance",
            message="Scheduled maintenance",
            dedup_key="maint:2026-12",
        )
        self.assertIsNotNone(n1)
        self.assertIsNone(n2)

        # Complaint submission & status update
        comp = submit_complaint(
            customer=self.customer1,
            category=Complaint.Category.LEAKAGE,
            description="Pipe leaking near main gate.",
        )
        self.assertEqual(comp.status, Complaint.Status.SUBMITTED)
        update_complaint(
            complaint=comp,
            actor=self.billing_officer,
            status=Complaint.Status.RESOLVED,
            resolution_notes="Repaired by technician.",
        )
        comp.refresh_from_db()
        self.assertEqual(comp.status, Complaint.Status.RESOLVED)
        self.assertTrue(AuditLog.objects.filter(action="COMPLAINT_UPDATED").exists())

    def test_dashboard_reports_csv_api_and_bill_adjust_cancel(self):
        client = Client()
        client.force_login(self.admin)

        # Verify all major dashboard & management pages render 200 OK
        for url_name in [
            "dashboard",
            "reports",
            "accounts:staff_list",
            "accounts:settings",
            "audit:list",
            "customers:list",
            "meters:list",
            "meters:reading_list",
            "billing:period_list",
            "billing:tariff_list",
            "billing:bill_list",
            "payments:list",
            "complaints:list",
            "notifications:list",
        ]:
            resp = client.get(reverse(url_name))
            self.assertEqual(resp.status_code, 200, f"Failed on {url_name}")

        # Verify CSV exports
        for report_type in ["outstanding", "payments", "readings", "complaints"]:
            resp = client.get(reverse("export_csv", kwargs={"report_type": report_type}))
            self.assertEqual(resp.status_code, 200)
            self.assertEqual(resp["Content-Type"], "text/csv")

        # Verify DRF API endpoints
        for api_path in ["/api/v1/customers/", "/api/v1/bills/", "/api/v1/payments/", "/api/v1/audit/"]:
            resp = client.get(api_path)
            self.assertEqual(resp.status_code, 200, f"Failed on {api_path}")

        # Verify bill adjustment and cancellation
        reading = submit_meter_reading(
            meter=self.meter1,
            billing_period=self.period1,
            reading_date=date(2026, 11, 28),
            current_reading=Decimal("20.00"),
            submitted_by=self.reader1,
        )
        approve_meter_reading(reading=reading, approver=self.billing_officer)
        bill = generate_bill_from_reading(reading=reading, created_by=self.billing_officer)
        adjust_bill(
            bill=bill,
            adjustment_amount=Decimal("-10.00"),
            reason="Leakage allowance",
            actor=self.billing_officer,
        )
        bill.refresh_from_db()
        self.assertEqual(bill.total_amount, Decimal("100.00"))
        cancel_bill(bill=bill, reason="Duplicate test", actor=self.billing_officer)
        bill.refresh_from_db()
        self.assertEqual(bill.status, Bill.Status.CANCELLED)
