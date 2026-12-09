from datetime import date
from decimal import Decimal
from django.contrib.auth import authenticate
from django.core.exceptions import PermissionDenied, ValidationError as DjangoValidationError
from django.db.models import Q, Sum
from rest_framework import serializers, status, viewsets
from rest_framework.authtoken.models import Token
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response

from accounts.models import SystemSetting, User
from accounts.permissions import HasRolePermission
from audit.models import AuditLog
from audit.services import log_action
from billing.models import Bill, BillItem, BillingPeriod, Tariff, TariffSlab
from billing.services import adjust_bill, cancel_bill, generate_bill_from_reading, issue_bill
from complaints.models import Complaint
from complaints.services import update_complaint
from customers.models import Customer
from meters.models import MeterReading, WaterMeter
from meters.services import approve_meter_reading, reject_meter_reading, replace_water_meter, submit_meter_reading
from notifications.models import Notification
from notifications.services import send_announcement
from payments.models import BankTransaction, PaymentAllocation
from payments.services import (
    allocate_payment_to_bill,
    reconcile_transaction,
    record_bank_transaction,
    reject_bank_transaction,
    reverse_bank_transaction,
    verify_bank_transaction,
)
from telegram_bot.services import generate_linking_otp


def _user_payload(user: User) -> dict:
    return {
        "id": user.id,
        "username": user.username,
        "first_name": user.first_name,
        "last_name": user.last_name,
        "full_name": user.get_full_name() or user.username,
        "email": user.email,
        "role": user.role,
        "role_display": user.get_role_display(),
        "is_super_admin": user.is_super_admin,
        "can_manage_tariffs": user.can_manage_tariffs(),
        "can_approve_readings": user.can_approve_readings(),
    }


@api_view(["POST"])
@permission_classes([AllowAny])
def api_login(request):
    username = (request.data.get("username") or "").strip()
    password = request.data.get("password") or ""
    user = authenticate(request, username=username, password=password)
    if not user or not user.is_active:
        return Response({"detail": "Invalid username or password."}, status=status.HTTP_401_UNAUTHORIZED)
    token, _ = Token.objects.get_or_create(user=user)
    log_action(user, "API_LOGIN", instance=user, request=request)
    return Response({"token": token.key, "user": _user_payload(user)})


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def api_logout(request):
    Token.objects.filter(user=request.user).delete()
    return Response({"detail": "Logged out."})


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def api_me(request):
    return Response({"user": _user_payload(request.user)})


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def api_dashboard_overview(request):
    active_bills = Bill.objects.exclude(status=Bill.Status.CANCELLED)
    issued_bills = active_bills.exclude(status=Bill.Status.DRAFT)
    total_billed = issued_bills.aggregate(total=Sum("total_amount"))["total"] or Decimal("0.00")
    total_outstanding = issued_bills.aggregate(total=Sum("outstanding_balance"))["total"] or Decimal("0.00")
    total_verified = (
        BankTransaction.objects.filter(status=BankTransaction.Status.VERIFIED).aggregate(total=Sum("amount"))["total"]
        or Decimal("0.00")
    )
    return Response(
        {
            "office_name": SystemSetting.get_solo().office_name,
            "kpis": {
                "total_customers": Customer.objects.filter(status=Customer.Status.ACTIVE).count(),
                "active_meters": WaterMeter.objects.filter(status=WaterMeter.Status.ACTIVE).count(),
                "pending_readings": MeterReading.objects.filter(status=MeterReading.Status.PENDING).count(),
                "bills_issued": issued_bills.count(),
                "total_billed": str(total_billed),
                "total_verified_payments": str(total_verified),
                "outstanding_balances": str(total_outstanding),
                "overdue_bills": Bill.objects.filter(status=Bill.Status.OVERDUE).count(),
                "pending_complaints": Complaint.objects.filter(
                    status__in=[Complaint.Status.SUBMITTED, Complaint.Status.ASSIGNED, Complaint.Status.IN_PROGRESS]
                ).count(),
            },
            "recent_bills": BillSerializer(active_bills.select_related("customer", "meter", "billing_period").order_by("-created_at")[:8], many=True).data,
            "recent_transactions": BankTransactionSerializer(
                BankTransaction.objects.select_related("customer").order_by("-transaction_date", "-id")[:8], many=True
            ).data,
        }
    )


class CustomerSerializer(serializers.ModelSerializer):
    is_telegram_linked = serializers.BooleanField(read_only=True)
    category_display = serializers.CharField(source="get_category_display", read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)

    class Meta:
        model = Customer
        fields = [
            "id", "customer_code", "full_name", "phone_number", "address", "kebele",
            "category", "category_display", "status", "status_display", "assigned_reader",
            "registration_date", "notes", "is_telegram_linked",
        ]
        read_only_fields = ["customer_code", "registration_date"]


class CustomerViewSet(viewsets.ModelViewSet):
    serializer_class = CustomerSerializer
    permission_classes = [HasRolePermission]
    allowed_roles = (User.Role.SUPER_ADMIN, User.Role.BILLING_OFFICER, User.Role.METER_READER, User.Role.PAYMENT_OFFICER)

    def get_queryset(self):
        qs = Customer.objects.all()
        if self.request.user.is_meter_reader and not self.request.user.is_super_admin:
            qs = qs.filter(assigned_reader=self.request.user)
        q = self.request.query_params.get("q", "").strip()
        category = self.request.query_params.get("category", "").strip()
        status_param = self.request.query_params.get("status", "").strip()
        if q:
            qs = qs.filter(Q(customer_code__icontains=q) | Q(full_name__icontains=q) | Q(phone_number__icontains=q))
        if category:
            qs = qs.filter(category=category)
        if status_param:
            qs = qs.filter(status=status_param)
        return qs

    def perform_create(self, serializer):
        if not (self.request.user.is_super_admin or self.request.user.is_billing_officer):
            raise PermissionDenied("Not authorized to create customers.")
        obj = serializer.save()
        log_action(self.request.user, "CUSTOMER_CREATED", instance=obj, details={"customer_code": obj.customer_code}, request=self.request)

    def perform_update(self, serializer):
        if not (self.request.user.is_super_admin or self.request.user.is_billing_officer):
            raise PermissionDenied("Not authorized to update customers.")
        obj = serializer.save()
        log_action(self.request.user, "CUSTOMER_UPDATED", instance=obj, details={"customer_code": obj.customer_code}, request=self.request)

    @action(detail=True, methods=["post"])
    def deactivate(self, request, pk=None):
        if not (request.user.is_super_admin or request.user.is_billing_officer):
            raise PermissionDenied("Not authorized.")
        customer = self.get_object()
        customer.status = Customer.Status.INACTIVE
        customer.save(update_fields=["status", "updated_at"])
        log_action(request.user, "CUSTOMER_DEACTIVATED", instance=customer, request=request)
        return Response({"status": customer.status})

    @action(detail=True, methods=["post"])
    def reactivate(self, request, pk=None):
        if not (request.user.is_super_admin or request.user.is_billing_officer):
            raise PermissionDenied("Not authorized.")
        customer = self.get_object()
        if customer.status == Customer.Status.ACTIVE:
            return Response({"detail": "Customer is already active."}, status=status.HTTP_400_BAD_REQUEST)
        old_status = customer.status
        customer.status = Customer.Status.ACTIVE
        customer.save(update_fields=["status", "updated_at"])
        log_action(
            request.user,
            "CUSTOMER_REACTIVATED",
            instance=customer,
            details={"customer_code": customer.customer_code, "old_status": old_status},
            request=request,
        )
        return Response({"status": customer.status})

    @action(detail=True, methods=["post"], url_path="telegram-otp")
    def telegram_otp(self, request, pk=None):
        if not (request.user.is_super_admin or request.user.is_billing_officer):
            raise PermissionDenied("Not authorized.")
        customer = self.get_object()
        code = generate_linking_otp(customer=customer, actor=request.user, request=request)
        return Response({"customer_code": customer.customer_code, "otp": code})


class WaterMeterSerializer(serializers.ModelSerializer):
    customer_code = serializers.CharField(source="customer.customer_code", read_only=True)
    customer_name = serializers.CharField(source="customer.full_name", read_only=True)

    class Meta:
        model = WaterMeter
        fields = ["id", "meter_number", "customer", "customer_code", "customer_name", "installation_date", "initial_reading", "status", "serial_number", "notes"]


class WaterMeterViewSet(viewsets.ModelViewSet):
    serializer_class = WaterMeterSerializer
    permission_classes = [HasRolePermission]
    allowed_roles = (User.Role.SUPER_ADMIN, User.Role.BILLING_OFFICER, User.Role.METER_READER, User.Role.PAYMENT_OFFICER)

    def get_queryset(self):
        qs = WaterMeter.objects.select_related("customer").all()
        if self.request.user.is_meter_reader and not self.request.user.is_super_admin:
            qs = qs.filter(customer__assigned_reader=self.request.user)
        return qs

    def perform_create(self, serializer):
        if not (self.request.user.is_super_admin or self.request.user.is_billing_officer):
            raise PermissionDenied("Not authorized to register meters.")
        obj = serializer.save()
        log_action(self.request.user, "METER_CREATED", instance=obj, details={"meter_number": obj.meter_number}, request=self.request)

    @action(detail=True, methods=["post"])
    def replace(self, request, pk=None):
        if not (request.user.is_super_admin or request.user.is_billing_officer):
            raise PermissionDenied("Not authorized to replace meters.")
        old_meter = self.get_object()
        try:
            history = replace_water_meter(
                old_meter=old_meter,
                new_meter_number=request.data.get("new_meter_number", ""),
                serial_number=request.data.get("serial_number", ""),
                replacement_date=date.fromisoformat(request.data["replacement_date"]),
                old_meter_final_reading=Decimal(str(request.data["old_meter_final_reading"])),
                new_meter_initial_reading=Decimal(str(request.data.get("new_meter_initial_reading", "0.00"))),
                reason=request.data.get("reason", ""),
                recorded_by=request.user,
                request=request,
            )
            return Response({"new_meter_number": history.new_meter.meter_number})
        except (DjangoValidationError, KeyError, ValueError) as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)


class MeterReadingSerializer(serializers.ModelSerializer):
    meter_number = serializers.CharField(source="meter.meter_number", read_only=True)
    customer_code = serializers.CharField(source="meter.customer.customer_code", read_only=True)
    period_code = serializers.CharField(source="billing_period.code", read_only=True)

    class Meta:
        model = MeterReading
        fields = [
            "id", "meter", "meter_number", "customer_code", "billing_period", "period_code",
            "reading_date", "previous_reading", "current_reading", "consumption",
            "is_reset_or_replacement", "is_suspicious", "suspicious_reason", "remarks", "status",
        ]


class MeterReadingViewSet(viewsets.ModelViewSet):
    serializer_class = MeterReadingSerializer
    permission_classes = [HasRolePermission]
    allowed_roles = (User.Role.SUPER_ADMIN, User.Role.BILLING_OFFICER, User.Role.METER_READER)

    def get_queryset(self):
        qs = MeterReading.objects.select_related("meter", "meter__customer", "billing_period").all()
        if self.request.user.is_meter_reader and not self.request.user.is_super_admin:
            qs = qs.filter(submitted_by=self.request.user)
        return qs

    def create(self, request, *args, **kwargs):
        try:
            meter = WaterMeter.objects.select_related("customer").get(pk=request.data["meter"])
            period = BillingPeriod.objects.get(pk=request.data["billing_period"])
            if request.user.is_meter_reader and not request.user.is_super_admin:
                if meter.customer.assigned_reader_id and meter.customer.assigned_reader_id != request.user.id:
                    raise PermissionDenied("You can only submit readings for your assigned customers.")
            reading = submit_meter_reading(
                meter=meter,
                billing_period=period,
                reading_date=date.fromisoformat(request.data["reading_date"]),
                current_reading=Decimal(str(request.data["current_reading"])),
                submitted_by=request.user,
                remarks=request.data.get("remarks", ""),
                is_reset_or_replacement=bool(request.data.get("is_reset_or_replacement", False)),
                request=request,
            )
            return Response(MeterReadingSerializer(reading).data, status=status.HTTP_201_CREATED)
        except (DjangoValidationError, KeyError, ValueError, WaterMeter.DoesNotExist, BillingPeriod.DoesNotExist) as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        reading = self.get_object()
        try:
            approve_meter_reading(reading=reading, approver=request.user, request=request)
            return Response({"status": "APPROVED"})
        except DjangoValidationError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=True, methods=["post"])
    def reject(self, request, pk=None):
        reading = self.get_object()
        try:
            reject_meter_reading(reading=reading, reviewer=request.user, reason=request.data.get("reason", ""), request=request)
            return Response({"status": "REJECTED"})
        except DjangoValidationError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)


class BillingPeriodSerializer(serializers.ModelSerializer):
    class Meta:
        model = BillingPeriod
        fields = ["id", "code", "name", "start_date", "end_date", "due_date", "is_closed"]


class BillingPeriodViewSet(viewsets.ModelViewSet):
    queryset = BillingPeriod.objects.all()
    serializer_class = BillingPeriodSerializer
    permission_classes = [HasRolePermission]
    allowed_roles = (User.Role.SUPER_ADMIN, User.Role.BILLING_OFFICER, User.Role.METER_READER)


class TariffSlabSerializer(serializers.ModelSerializer):
    class Meta:
        model = TariffSlab
        fields = ["id", "min_units", "max_units", "rate_per_unit", "order"]


class TariffSerializer(serializers.ModelSerializer):
    slabs = TariffSlabSerializer(many=True, read_only=True)

    class Meta:
        model = Tariff
        fields = ["id", "name", "category", "fixed_charge", "effective_from", "effective_to", "is_active", "slabs"]


class TariffViewSet(viewsets.ModelViewSet):
    queryset = Tariff.objects.prefetch_related("slabs").all()
    serializer_class = TariffSerializer
    permission_classes = [HasRolePermission]
    allowed_roles = (User.Role.SUPER_ADMIN, User.Role.BILLING_OFFICER)

    def perform_create(self, serializer):
        if not self.request.user.can_manage_tariffs():
            raise PermissionDenied("Not authorized to manage tariffs.")
        obj = serializer.save(created_by=self.request.user)
        log_action(self.request.user, "TARIFF_CREATED", instance=obj, request=self.request)

    @action(detail=True, methods=["post"], url_path="add-slab")
    def add_slab(self, request, pk=None):
        if not request.user.can_manage_tariffs():
            raise PermissionDenied("Not authorized to manage tariffs.")
        tariff = self.get_object()
        slab = TariffSlab(
            tariff=tariff,
            min_units=Decimal(str(request.data["min_units"])),
            max_units=Decimal(str(request.data["max_units"])) if request.data.get("max_units") not in (None, "") else None,
            rate_per_unit=Decimal(str(request.data["rate_per_unit"])),
            order=int(request.data.get("order", 1)),
        )
        try:
            slab.full_clean()
            slab.save()
            return Response(TariffSlabSerializer(slab).data, status=status.HTTP_201_CREATED)
        except DjangoValidationError as exc:
            return Response({"detail": "; ".join(exc.messages)}, status=status.HTTP_400_BAD_REQUEST)


class BillItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = BillItem
        fields = ["id", "description", "units", "unit_rate", "amount"]


class BillSerializer(serializers.ModelSerializer):
    customer_code = serializers.CharField(source="customer.customer_code", read_only=True)
    customer_name = serializers.CharField(source="customer.full_name", read_only=True)
    meter_number = serializers.CharField(source="meter.meter_number", read_only=True)
    period_code = serializers.CharField(source="billing_period.code", read_only=True)
    items = BillItemSerializer(many=True, read_only=True)

    class Meta:
        model = Bill
        fields = [
            "id", "bill_number", "customer", "customer_code", "customer_name",
            "meter", "meter_number", "billing_period", "period_code", "consumption",
            "fixed_charge", "consumption_charge", "subtotal", "adjustment_amount",
            "total_amount", "amount_paid", "outstanding_balance", "issue_date",
            "due_date", "status", "items",
        ]


class BillViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = BillSerializer
    permission_classes = [HasRolePermission]
    allowed_roles = (User.Role.SUPER_ADMIN, User.Role.BILLING_OFFICER, User.Role.PAYMENT_OFFICER)

    def get_queryset(self):
        qs = Bill.objects.select_related("customer", "meter", "billing_period").prefetch_related("items").all()
        status_param = self.request.query_params.get("status", "").strip()
        customer_id = self.request.query_params.get("customer", "").strip()
        if status_param:
            qs = qs.filter(status=status_param)
        if customer_id:
            qs = qs.filter(customer_id=customer_id)
        return qs

    @action(detail=False, methods=["post"])
    def generate(self, request):
        if not (request.user.is_super_admin or request.user.is_billing_officer):
            raise PermissionDenied("Not authorized to generate bills.")
        readings = MeterReading.objects.filter(status=MeterReading.Status.APPROVED, bill__isnull=True)
        created = 0
        errors = []
        for r in readings:
            try:
                generate_bill_from_reading(reading=r, created_by=request.user, request=request)
                created += 1
            except DjangoValidationError as exc:
                errors.append(f"Reading #{r.pk}: {exc}")
        return Response({"generated": created, "errors": errors})

    @action(detail=True, methods=["post"])
    def issue(self, request, pk=None):
        bill = self.get_object()
        try:
            issue_bill(bill=bill, issuer=request.user, request=request)
            return Response({"status": bill.status})
        except DjangoValidationError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=True, methods=["post"])
    def adjust(self, request, pk=None):
        bill = self.get_object()
        try:
            adjust_bill(
                bill=bill,
                adjustment_amount=Decimal(str(request.data["adjustment_amount"])),
                reason=request.data.get("reason", ""),
                actor=request.user,
                request=request,
            )
            return Response(BillSerializer(bill).data)
        except (DjangoValidationError, KeyError, ValueError) as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        bill = self.get_object()
        try:
            cancel_bill(bill=bill, reason=request.data.get("reason", ""), actor=request.user, request=request)
            return Response({"status": bill.status})
        except DjangoValidationError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)


class PaymentAllocationSerializer(serializers.ModelSerializer):
    bill_number = serializers.CharField(source="bill.bill_number", read_only=True)

    class Meta:
        model = PaymentAllocation
        fields = ["id", "receipt_number", "bill", "bill_number", "amount", "allocated_at", "is_reversed"]


class BankTransactionSerializer(serializers.ModelSerializer):
    customer_code = serializers.CharField(source="customer.customer_code", read_only=True)
    customer_name = serializers.CharField(source="customer.full_name", read_only=True)
    unallocated_amount = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True)
    allocations = PaymentAllocationSerializer(many=True, read_only=True)

    class Meta:
        model = BankTransaction
        fields = [
            "id", "customer", "customer_code", "customer_name", "bank_name",
            "transaction_reference", "amount", "allocated_amount", "unallocated_amount",
            "transaction_date", "status", "reconciled", "notes", "allocations",
        ]


class BankTransactionViewSet(viewsets.ModelViewSet):
    queryset = BankTransaction.objects.select_related("customer").prefetch_related("allocations__bill").all()
    serializer_class = BankTransactionSerializer
    permission_classes = [HasRolePermission]
    allowed_roles = (User.Role.SUPER_ADMIN, User.Role.PAYMENT_OFFICER, User.Role.BILLING_OFFICER)

    def create(self, request, *args, **kwargs):
        try:
            customer = Customer.objects.get(pk=request.data["customer"])
            tx = record_bank_transaction(
                customer=customer,
                bank_name=request.data["bank_name"],
                transaction_reference=request.data["transaction_reference"],
                amount=Decimal(str(request.data["amount"])),
                transaction_date=date.fromisoformat(request.data["transaction_date"]),
                recorded_by=request.user,
                notes=request.data.get("notes", ""),
                request=request,
            )
            return Response(BankTransactionSerializer(tx).data, status=status.HTTP_201_CREATED)
        except (DjangoValidationError, KeyError, ValueError, Customer.DoesNotExist) as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=True, methods=["post"])
    def verify(self, request, pk=None):
        tx = self.get_object()
        try:
            verify_bank_transaction(tx=tx, verifier=request.user, request=request)
            return Response({"status": "VERIFIED"})
        except DjangoValidationError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=True, methods=["post"])
    def reject(self, request, pk=None):
        tx = self.get_object()
        try:
            reject_bank_transaction(tx=tx, verifier=request.user, reason=request.data.get("reason", ""), request=request)
            return Response({"status": "REJECTED"})
        except DjangoValidationError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=True, methods=["post"])
    def allocate(self, request, pk=None):
        tx = self.get_object()
        try:
            bill = Bill.objects.get(pk=request.data["bill_id"])
            alloc = allocate_payment_to_bill(
                tx=tx, bill=bill, amount=Decimal(str(request.data["amount"])), actor=request.user, request=request
            )
            return Response(PaymentAllocationSerializer(alloc).data)
        except (DjangoValidationError, KeyError, ValueError, Bill.DoesNotExist) as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=True, methods=["post"])
    def reverse(self, request, pk=None):
        tx = self.get_object()
        try:
            reverse_bank_transaction(tx=tx, actor=request.user, reason=request.data.get("reason", ""), request=request)
            return Response({"status": "REVERSED"})
        except DjangoValidationError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=True, methods=["post"])
    def reconcile(self, request, pk=None):
        tx = self.get_object()
        try:
            reconcile_transaction(tx=tx, actor=request.user, request=request)
            return Response({"reconciled": True})
        except DjangoValidationError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)


class ComplaintSerializer(serializers.ModelSerializer):
    customer_code = serializers.CharField(source="customer.customer_code", read_only=True)
    customer_name = serializers.CharField(source="customer.full_name", read_only=True)

    class Meta:
        model = Complaint
        fields = ["id", "complaint_number", "customer", "customer_code", "customer_name", "category", "description", "status", "assigned_to", "resolution_notes", "created_at"]


class ComplaintViewSet(viewsets.ModelViewSet):
    queryset = Complaint.objects.select_related("customer").all()
    serializer_class = ComplaintSerializer
    permission_classes = [HasRolePermission]
    allowed_roles = (User.Role.SUPER_ADMIN, User.Role.BILLING_OFFICER)

    def partial_update(self, request, *args, **kwargs):
        comp = self.get_object()
        assigned_user = None
        if request.data.get("assigned_to"):
            assigned_user = User.objects.filter(pk=request.data["assigned_to"]).first()
        updated = update_complaint(
            complaint=comp,
            actor=request.user,
            status=request.data.get("status"),
            assigned_to=assigned_user,
            resolution_notes=request.data.get("resolution_notes"),
            request=request,
        )
        return Response(ComplaintSerializer(updated).data)


class NotificationSerializer(serializers.ModelSerializer):
    customer_code = serializers.CharField(source="customer.customer_code", read_only=True, default="")

    class Meta:
        model = Notification
        fields = ["id", "customer", "customer_code", "notification_type", "title", "message", "status", "created_at"]


class NotificationViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Notification.objects.select_related("customer").all()
    serializer_class = NotificationSerializer
    permission_classes = [HasRolePermission]
    allowed_roles = (User.Role.SUPER_ADMIN, User.Role.BILLING_OFFICER)

    @action(detail=False, methods=["post"])
    def announce(self, request):
        count = send_announcement(
            title=request.data.get("title", ""),
            message=request.data.get("message", ""),
            actor=request.user,
            category=request.data.get("category", ""),
            request=request,
        )
        return Response({"queued": count})


class AuditLogSerializer(serializers.ModelSerializer):
    username = serializers.CharField(source="user.username", read_only=True, default="system")

    class Meta:
        model = AuditLog
        fields = ["id", "user", "username", "action", "model_name", "object_id", "details", "ip_address", "timestamp"]


class AuditLogViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = AuditLog.objects.select_related("user").all()
    serializer_class = AuditLogSerializer
    permission_classes = [HasRolePermission]
    allowed_roles = (User.Role.SUPER_ADMIN,)
