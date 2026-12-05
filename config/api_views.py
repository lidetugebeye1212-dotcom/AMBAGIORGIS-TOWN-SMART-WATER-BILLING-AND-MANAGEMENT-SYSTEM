from rest_framework import serializers, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from accounts.models import User
from accounts.permissions import HasRolePermission
from audit.models import AuditLog
from billing.models import Bill, BillingPeriod, Tariff
from billing.services import generate_bill_from_reading, issue_bill
from complaints.models import Complaint
from customers.models import Customer
from meters.models import MeterReading, WaterMeter
from meters.services import approve_meter_reading
from payments.models import BankTransaction
from payments.services import verify_bank_transaction


class CustomerSerializer(serializers.ModelSerializer):
    class Meta:
        model = Customer
        fields = ["id", "customer_code", "full_name", "phone_number", "address", "kebele", "category", "status", "registration_date"]


class CustomerViewSet(viewsets.ModelViewSet):
    serializer_class = CustomerSerializer
    permission_classes = [HasRolePermission]
    allowed_roles = (User.Role.SUPER_ADMIN, User.Role.BILLING_OFFICER, User.Role.METER_READER, User.Role.PAYMENT_OFFICER)

    def get_queryset(self):
        qs = Customer.objects.all()
        if self.request.user.is_meter_reader and not self.request.user.is_super_admin:
            qs = qs.filter(assigned_reader=self.request.user)
        return qs


class WaterMeterSerializer(serializers.ModelSerializer):
    class Meta:
        model = WaterMeter
        fields = ["id", "meter_number", "customer", "installation_date", "initial_reading", "status"]


class WaterMeterViewSet(viewsets.ModelViewSet):
    queryset = WaterMeter.objects.select_related("customer").all()
    serializer_class = WaterMeterSerializer
    permission_classes = [HasRolePermission]
    allowed_roles = (User.Role.SUPER_ADMIN, User.Role.BILLING_OFFICER, User.Role.METER_READER)


class MeterReadingSerializer(serializers.ModelSerializer):
    class Meta:
        model = MeterReading
        fields = ["id", "meter", "billing_period", "reading_date", "previous_reading", "current_reading", "consumption", "status", "is_suspicious"]


class MeterReadingViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = MeterReading.objects.select_related("meter", "billing_period").all()
    serializer_class = MeterReadingSerializer
    permission_classes = [HasRolePermission]
    allowed_roles = (User.Role.SUPER_ADMIN, User.Role.BILLING_OFFICER, User.Role.METER_READER)

    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        reading = self.get_object()
        approve_meter_reading(reading=reading, approver=request.user, request=request)
        return Response({"status": "APPROVED"})


class TariffSerializer(serializers.ModelSerializer):
    class Meta:
        model = Tariff
        fields = ["id", "name", "category", "fixed_charge", "effective_from", "effective_to", "is_active"]


class TariffViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Tariff.objects.all()
    serializer_class = TariffSerializer
    permission_classes = [HasRolePermission]
    allowed_roles = (User.Role.SUPER_ADMIN, User.Role.BILLING_OFFICER)


class BillSerializer(serializers.ModelSerializer):
    class Meta:
        model = Bill
        fields = ["id", "bill_number", "customer", "meter", "billing_period", "consumption", "total_amount", "amount_paid", "outstanding_balance", "due_date", "status"]


class BillViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Bill.objects.select_related("customer", "meter", "billing_period").all()
    serializer_class = BillSerializer
    permission_classes = [HasRolePermission]
    allowed_roles = (User.Role.SUPER_ADMIN, User.Role.BILLING_OFFICER, User.Role.PAYMENT_OFFICER)

    @action(detail=True, methods=["post"])
    def issue(self, request, pk=None):
        bill = self.get_object()
        issue_bill(bill=bill, issuer=request.user, request=request)
        return Response({"status": bill.status})


class BankTransactionSerializer(serializers.ModelSerializer):
    class Meta:
        model = BankTransaction
        fields = ["id", "customer", "bank_name", "transaction_reference", "amount", "allocated_amount", "transaction_date", "status", "reconciled"]


class BankTransactionViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = BankTransaction.objects.select_related("customer").all()
    serializer_class = BankTransactionSerializer
    permission_classes = [HasRolePermission]
    allowed_roles = (User.Role.SUPER_ADMIN, User.Role.PAYMENT_OFFICER, User.Role.BILLING_OFFICER)

    @action(detail=True, methods=["post"])
    def verify(self, request, pk=None):
        tx = self.get_object()
        verify_bank_transaction(tx=tx, verifier=request.user, request=request)
        return Response({"status": "VERIFIED"})


class ComplaintSerializer(serializers.ModelSerializer):
    class Meta:
        model = Complaint
        fields = ["id", "complaint_number", "customer", "category", "description", "status", "created_at"]


class ComplaintViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Complaint.objects.select_related("customer").all()
    serializer_class = ComplaintSerializer
    permission_classes = [HasRolePermission]
    allowed_roles = (User.Role.SUPER_ADMIN, User.Role.BILLING_OFFICER)


class AuditLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = AuditLog
        fields = ["id", "user", "action", "model_name", "object_id", "details", "timestamp"]


class AuditLogViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = AuditLog.objects.select_related("user").all()
    serializer_class = AuditLogSerializer
    permission_classes = [HasRolePermission]
    allowed_roles = (User.Role.SUPER_ADMIN,)
