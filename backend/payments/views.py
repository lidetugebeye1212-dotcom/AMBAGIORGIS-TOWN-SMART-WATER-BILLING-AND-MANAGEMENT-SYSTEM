from decimal import Decimal
from django.contrib import messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.generic import DetailView, ListView

from accounts.models import User
from accounts.permissions import RoleRequiredMixin, role_required
from billing.models import Bill
from .forms import BankTransactionForm
from .models import BankTransaction, PaymentAllocation
from .services import (
    allocate_payment_to_bill,
    reconcile_transaction,
    record_bank_transaction,
    reject_bank_transaction,
    reverse_bank_transaction,
    verify_bank_transaction,
)


class BankTransactionListView(RoleRequiredMixin, ListView):
    allowed_roles = (
        User.Role.SUPER_ADMIN,
        User.Role.PAYMENT_OFFICER,
        User.Role.BILLING_OFFICER,
    )
    model = BankTransaction
    template_name = "payments/transaction_list.html"
    context_object_name = "transactions"
    paginate_by = 25

    def get_queryset(self):
        qs = super().get_queryset().select_related("customer", "verified_by", "recorded_by")
        status = self.request.GET.get("status", "").strip()
        q = self.request.GET.get("q", "").strip()
        if status:
            qs = qs.filter(status=status)
        if q:
            qs = qs.filter(
                Q(transaction_reference__icontains=q)
                | Q(customer__customer_code__icontains=q)
                | Q(customer__full_name__icontains=q)
                | Q(bank_name__icontains=q)
            )
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["statuses"] = BankTransaction.Status.choices
        return ctx


class BankTransactionDetailView(RoleRequiredMixin, DetailView):
    allowed_roles = (
        User.Role.SUPER_ADMIN,
        User.Role.PAYMENT_OFFICER,
        User.Role.BILLING_OFFICER,
    )
    model = BankTransaction
    template_name = "payments/transaction_detail.html"
    context_object_name = "tx"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        tx = self.object
        ctx["allocations"] = tx.allocations.select_related("bill", "allocated_by")
        ctx["unpaid_bills"] = Bill.objects.filter(
            customer=tx.customer,
            status__in=[Bill.Status.ISSUED, Bill.Status.PARTIALLY_PAID, Bill.Status.OVERDUE],
        ).order_by("due_date", "id")
        return ctx


@role_required(User.Role.SUPER_ADMIN, User.Role.PAYMENT_OFFICER)
def record_transaction_view(request):
    if request.method == "POST":
        form = BankTransactionForm(request.POST)
        if form.is_valid():
            try:
                tx = record_bank_transaction(
                    customer=form.cleaned_data["customer"],
                    bank_name=form.cleaned_data["bank_name"],
                    transaction_reference=form.cleaned_data["transaction_reference"],
                    amount=form.cleaned_data["amount"],
                    transaction_date=form.cleaned_data["transaction_date"],
                    recorded_by=request.user,
                    notes=form.cleaned_data["notes"],
                    request=request,
                )
                messages.success(request, f"Bank transaction {tx.transaction_reference} recorded.")
                return redirect("payments:detail", pk=tx.pk)
            except ValidationError as exc:
                form.add_error(None, exc.message)
    else:
        form = BankTransactionForm()
    return render(request, "payments/transaction_form.html", {"form": form})


@role_required(User.Role.SUPER_ADMIN, User.Role.PAYMENT_OFFICER)
def verify_transaction_view(request, pk):
    tx = get_object_or_404(BankTransaction, pk=pk)
    if request.method == "POST":
        try:
            verify_bank_transaction(tx=tx, verifier=request.user, request=request)
            messages.success(request, f"Transaction {tx.transaction_reference} verified.")
        except (ValidationError, PermissionDenied) as exc:
            messages.error(request, str(exc))
    return redirect("payments:detail", pk=tx.pk)


@role_required(User.Role.SUPER_ADMIN, User.Role.PAYMENT_OFFICER)
def reject_transaction_view(request, pk):
    tx = get_object_or_404(BankTransaction, pk=pk)
    if request.method == "POST":
        try:
            reject_bank_transaction(
                tx=tx, verifier=request.user, reason=request.POST.get("reason", ""), request=request
            )
            messages.warning(request, f"Transaction {tx.transaction_reference} rejected.")
        except (ValidationError, PermissionDenied) as exc:
            messages.error(request, str(exc))
    return redirect("payments:detail", pk=tx.pk)


@role_required(User.Role.SUPER_ADMIN, User.Role.PAYMENT_OFFICER)
def allocate_payment_view(request, pk):
    tx = get_object_or_404(BankTransaction, pk=pk)
    if request.method == "POST":
        bill = get_object_or_404(Bill, pk=request.POST.get("bill_id"))
        try:
            amount = Decimal(request.POST.get("amount", "0"))
            alloc = allocate_payment_to_bill(
                tx=tx, bill=bill, amount=amount, actor=request.user, request=request
            )
            messages.success(
                request,
                f"Allocated {alloc.amount} ETB to {bill.bill_number}. Receipt: {alloc.receipt_number}",
            )
        except Exception as exc:
            messages.error(request, str(exc))
    return redirect("payments:detail", pk=tx.pk)


@role_required(User.Role.SUPER_ADMIN, User.Role.PAYMENT_OFFICER)
def reverse_transaction_view(request, pk):
    tx = get_object_or_404(BankTransaction, pk=pk)
    if request.method == "POST":
        try:
            reverse_bank_transaction(
                tx=tx, actor=request.user, reason=request.POST.get("reason", ""), request=request
            )
            messages.warning(request, f"Transaction {tx.transaction_reference} reversed.")
        except (ValidationError, PermissionDenied) as exc:
            messages.error(request, str(exc))
    return redirect("payments:detail", pk=tx.pk)


@role_required(User.Role.SUPER_ADMIN, User.Role.PAYMENT_OFFICER)
def reconcile_transaction_view(request, pk):
    tx = get_object_or_404(BankTransaction, pk=pk)
    if request.method == "POST":
        try:
            reconcile_transaction(tx=tx, actor=request.user, request=request)
            messages.success(request, f"Transaction {tx.transaction_reference} marked reconciled.")
        except (ValidationError, PermissionDenied) as exc:
            messages.error(request, str(exc))
    return redirect("payments:detail", pk=tx.pk)


@role_required(User.Role.SUPER_ADMIN, User.Role.PAYMENT_OFFICER, User.Role.BILLING_OFFICER)
def receipt_view(request, pk):
    allocation = get_object_or_404(
        PaymentAllocation.objects.select_related("transaction", "bill", "bill__customer", "allocated_by"),
        pk=pk,
    )
    return render(request, "payments/receipt.html", {"allocation": allocation})
