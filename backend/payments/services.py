from decimal import Decimal, ROUND_HALF_UP
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils import timezone

from accounts.models import SystemSetting, User
from audit.services import log_action
from billing.models import Bill
from .models import BankTransaction, PaymentAllocation


TWO_PLACES = Decimal("0.01")


def _quantize(value: Decimal) -> Decimal:
    return value.quantize(TWO_PLACES, rounding=ROUND_HALF_UP)


def _require_payment_officer(actor: User):
    if not (actor.is_super_admin or actor.is_payment_officer):
        raise PermissionDenied("Only Payment Officers or Super Administrators can manage payments.")


@transaction.atomic
def record_bank_transaction(
    *,
    customer,
    bank_name: str,
    transaction_reference: str,
    amount: Decimal,
    transaction_date,
    recorded_by: User,
    notes: str = "",
    request=None,
) -> BankTransaction:
    """Record a new bank transaction in PENDING status."""
    _require_payment_officer(recorded_by)
    ref = transaction_reference.strip()
    if not ref:
        raise ValidationError("Transaction reference is required.")
    if amount <= Decimal("0"):
        raise ValidationError("Transaction amount must be positive.")
    if BankTransaction.objects.filter(transaction_reference__iexact=ref).exists():
        raise ValidationError(f"Duplicate transaction reference: {ref}")

    tx = BankTransaction.objects.create(
        customer=customer,
        bank_name=bank_name.strip(),
        transaction_reference=ref,
        amount=_quantize(amount),
        transaction_date=transaction_date,
        status=BankTransaction.Status.PENDING,
        recorded_by=recorded_by,
        notes=notes,
    )
    log_action(
        recorded_by,
        "PAYMENT_RECORDED",
        instance=tx,
        details={
            "reference": tx.transaction_reference,
            "bank": tx.bank_name,
            "amount": str(tx.amount),
            "customer": customer.customer_code,
        },
        request=request,
    )
    return tx


@transaction.atomic
def verify_bank_transaction(*, tx: BankTransaction, verifier: User, request=None) -> BankTransaction:
    """Verify a pending bank transaction."""
    _require_payment_officer(verifier)
    tx = BankTransaction.objects.select_for_update().get(pk=tx.pk)
    if tx.status != BankTransaction.Status.PENDING:
        raise ValidationError(f"Only PENDING transactions can be verified (current status: {tx.status}).")

    tx.status = BankTransaction.Status.VERIFIED
    tx.verified_by = verifier
    tx.verified_at = timezone.now()
    tx.save(update_fields=["status", "verified_by", "verified_at"])

    log_action(
        verifier,
        "PAYMENT_VERIFIED",
        instance=tx,
        details={"reference": tx.transaction_reference, "amount": str(tx.amount)},
        request=request,
    )

    try:
        from notifications.services import notify_payment_verified

        notify_payment_verified(tx)
    except Exception:
        pass

    return tx


@transaction.atomic
def reject_bank_transaction(*, tx: BankTransaction, verifier: User, reason: str, request=None) -> BankTransaction:
    """Reject a pending bank transaction with a mandatory reason."""
    _require_payment_officer(verifier)
    if not reason.strip():
        raise ValidationError("A rejection reason is required.")

    tx = BankTransaction.objects.select_for_update().get(pk=tx.pk)
    if tx.status != BankTransaction.Status.PENDING:
        raise ValidationError(f"Only PENDING transactions can be rejected (current status: {tx.status}).")

    tx.status = BankTransaction.Status.REJECTED
    tx.verified_by = verifier
    tx.verified_at = timezone.now()
    tx.rejection_reason = reason.strip()
    tx.save(update_fields=["status", "verified_by", "verified_at", "rejection_reason"])

    log_action(
        verifier,
        "PAYMENT_REJECTED",
        instance=tx,
        details={"reference": tx.transaction_reference, "reason": tx.rejection_reason},
        request=request,
    )

    try:
        from notifications.services import notify_payment_rejected

        notify_payment_rejected(tx)
    except Exception:
        pass

    return tx


@transaction.atomic
def allocate_payment_to_bill(
    *,
    tx: BankTransaction,
    bill: Bill,
    amount: Decimal,
    actor: User,
    request=None,
) -> PaymentAllocation:
    """Atomically allocate a verified bank transaction to a bill using row locking."""
    _require_payment_officer(actor)
    amount = _quantize(amount)
    if amount <= Decimal("0"):
        raise ValidationError("Allocation amount must be greater than zero.")

    # Lock transaction and bill rows to prevent concurrent over-allocation
    tx = BankTransaction.objects.select_for_update().get(pk=tx.pk)
    bill = Bill.objects.select_for_update().get(pk=bill.pk)

    if tx.status != BankTransaction.Status.VERIFIED:
        raise ValidationError("Only VERIFIED transactions can be allocated.")

    if tx.customer_id != bill.customer_id:
        raise ValidationError("Transaction customer does not match bill customer.")

    if bill.status not in (Bill.Status.ISSUED, Bill.Status.PARTIALLY_PAID, Bill.Status.OVERDUE):
        raise ValidationError(f"Cannot allocate payment to a bill with status {bill.status}.")

    if amount > tx.unallocated_amount:
        raise ValidationError(
            f"Allocation ({amount} ETB) exceeds unallocated transaction balance ({tx.unallocated_amount} ETB)."
        )

    if amount > bill.outstanding_balance:
        raise ValidationError(
            f"Allocation ({amount} ETB) exceeds bill outstanding balance ({bill.outstanding_balance} ETB)."
        )

    allow_partial = SystemSetting.get_solo().allow_partial_payments
    if not allow_partial and amount < bill.outstanding_balance:
        raise ValidationError("Partial payments are disabled by office policy.")

    allocation = PaymentAllocation.objects.create(
        transaction=tx,
        bill=bill,
        amount=amount,
        allocated_by=actor,
    )

    tx.allocated_amount = _quantize(tx.allocated_amount + amount)
    tx.save(update_fields=["allocated_amount"])

    bill.amount_paid = _quantize(bill.amount_paid + amount)
    bill.outstanding_balance = _quantize(bill.total_amount - bill.amount_paid)
    bill.status = (
        Bill.Status.PAID if bill.outstanding_balance == Decimal("0.00") else Bill.Status.PARTIALLY_PAID
    )
    bill.save(update_fields=["amount_paid", "outstanding_balance", "status", "updated_at"])

    log_action(
        actor,
        "PAYMENT_ALLOCATED",
        instance=allocation,
        details={
            "receipt_number": allocation.receipt_number,
            "transaction_ref": tx.transaction_reference,
            "bill_number": bill.bill_number,
            "amount": str(amount),
            "remaining_bill_balance": str(bill.outstanding_balance),
        },
        request=request,
    )
    return allocation


@transaction.atomic
def reverse_bank_transaction(*, tx: BankTransaction, actor: User, reason: str, request=None) -> BankTransaction:
    """Reverse a verified transaction and all its active allocations without deleting records."""
    _require_payment_officer(actor)
    if not reason.strip():
        raise ValidationError("A reversal reason is required.")

    tx = BankTransaction.objects.select_for_update().get(pk=tx.pk)
    if tx.status != BankTransaction.Status.VERIFIED:
        raise ValidationError("Only VERIFIED transactions can be reversed.")

    active_allocations = list(tx.allocations.select_for_update().filter(is_reversed=False))
    now = timezone.now()
    for alloc in active_allocations:
        bill = Bill.objects.select_for_update().get(pk=alloc.bill_id)
        bill.amount_paid = _quantize(bill.amount_paid - alloc.amount)
        bill.outstanding_balance = _quantize(bill.total_amount - bill.amount_paid)
        if bill.amount_paid == Decimal("0.00"):
            bill.status = Bill.Status.OVERDUE if bill.due_date < timezone.localdate() else Bill.Status.ISSUED
        else:
            bill.status = Bill.Status.PARTIALLY_PAID
        bill.save(update_fields=["amount_paid", "outstanding_balance", "status", "updated_at"])

        alloc.is_reversed = True
        alloc.reversed_at = now
        alloc.reversed_by = actor
        alloc.reversal_reason = reason.strip()
        alloc.save(update_fields=["is_reversed", "reversed_at", "reversed_by", "reversal_reason"])

    tx.status = BankTransaction.Status.REVERSED
    tx.allocated_amount = Decimal("0.00")
    tx.notes = f"{tx.notes}\n[REVERSED]: {reason.strip()}".strip()
    tx.save(update_fields=["status", "allocated_amount", "notes"])

    log_action(
        actor,
        "PAYMENT_REVERSED",
        instance=tx,
        details={"reference": tx.transaction_reference, "reason": reason.strip()},
        request=request,
    )
    return tx


@transaction.atomic
def reconcile_transaction(*, tx: BankTransaction, actor: User, request=None) -> BankTransaction:
    """Mark a verified bank transaction as reconciled with bank statement."""
    _require_payment_officer(actor)
    tx = BankTransaction.objects.select_for_update().get(pk=tx.pk)
    if tx.status != BankTransaction.Status.VERIFIED:
        raise ValidationError("Only VERIFIED transactions can be reconciled.")
    if tx.reconciled:
        return tx

    tx.reconciled = True
    tx.reconciled_at = timezone.now()
    tx.reconciled_by = actor
    tx.save(update_fields=["reconciled", "reconciled_at", "reconciled_by"])

    log_action(
        actor,
        "PAYMENT_RECONCILED",
        instance=tx,
        details={"reference": tx.transaction_reference},
        request=request,
    )
    return tx
