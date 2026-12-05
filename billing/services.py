from decimal import Decimal, ROUND_HALF_UP
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from accounts.models import User
from audit.services import log_action
from meters.models import MeterReading
from .models import Bill, BillItem, BillingPeriod, Tariff


TWO_PLACES = Decimal("0.01")


def _quantize(value: Decimal) -> Decimal:
    return value.quantize(TWO_PLACES, rounding=ROUND_HALF_UP)


def resolve_tariff_for_customer(category: str, on_date) -> Tariff:
    """Find the active tariff for a customer category on a given date."""
    tariff = (
        Tariff.objects.filter(
            category=category,
            is_active=True,
            effective_from__lte=on_date,
        )
        .filter(Q(effective_to__isnull=True) | Q(effective_to__gte=on_date))
        .order_by("-effective_from")
        .first()
    )
    if not tariff:
        raise ValidationError(
            f"No active tariff configured for category '{category}' on {on_date}."
        )
    return tariff


def calculate_progressive_charge(tariff: Tariff, consumption: Decimal) -> tuple[Decimal, list[dict]]:
    """Calculate progressive slab charges using Decimal arithmetic only."""
    if consumption < Decimal("0"):
        raise ValidationError("Consumption cannot be negative.")

    slabs = list(tariff.slabs.order_by("order", "min_units"))
    if not slabs:
        raise ValidationError(f"Tariff '{tariff.name}' has no tariff slabs configured.")

    total_charge = Decimal("0.00")
    breakdown: list[dict] = []

    for slab in slabs:
        if consumption <= slab.min_units:
            continue
        upper = slab.max_units if slab.max_units is not None else consumption
        applicable_upper = min(consumption, upper)
        units_in_slab = applicable_upper - slab.min_units
        if units_in_slab <= Decimal("0"):
            continue
        slab_amount = _quantize(units_in_slab * slab.rate_per_unit)
        total_charge += slab_amount
        upper_label = f"{slab.max_units}" if slab.max_units is not None else "∞"
        breakdown.append(
            {
                "slab": slab,
                "description": f"Slab {slab.min_units}-{upper_label} m3",
                "units": units_in_slab,
                "unit_rate": slab.rate_per_unit,
                "amount": slab_amount,
            }
        )

    return _quantize(total_charge), breakdown


@transaction.atomic
def generate_bill_from_reading(*, reading: MeterReading, created_by: User, request=None) -> Bill:
    """Generate a Draft Bill from an approved MeterReading."""
    if not (created_by.is_super_admin or created_by.is_billing_officer):
        raise PermissionDenied("Only Billing Officers or Super Administrators can generate bills.")

    reading = MeterReading.objects.select_for_update().select_related(
        "meter", "meter__customer", "billing_period"
    ).get(pk=reading.pk)

    if reading.status != MeterReading.Status.APPROVED:
        raise ValidationError("Bills can only be generated from approved meter readings.")

    if hasattr(reading, "bill") and reading.bill.status != Bill.Status.CANCELLED:
        raise ValidationError(f"A bill ({reading.bill.bill_number}) already exists for this reading.")

    if Bill.objects.filter(
        meter=reading.meter,
        billing_period=reading.billing_period,
    ).exclude(status=Bill.Status.CANCELLED).exists():
        raise ValidationError(
            f"A bill already exists for meter {reading.meter.meter_number} in period {reading.billing_period.code}."
        )

    customer = reading.meter.customer
    tariff = resolve_tariff_for_customer(customer.category, reading.billing_period.end_date)
    consumption_charge, slab_items = calculate_progressive_charge(tariff, reading.consumption)
    fixed_charge = _quantize(tariff.fixed_charge)
    subtotal = _quantize(fixed_charge + consumption_charge)

    bill = Bill.objects.create(
        customer=customer,
        meter=reading.meter,
        meter_reading=reading,
        billing_period=reading.billing_period,
        tariff=tariff,
        consumption=reading.consumption,
        fixed_charge=fixed_charge,
        consumption_charge=consumption_charge,
        subtotal=subtotal,
        adjustment_amount=Decimal("0.00"),
        total_amount=subtotal,
        amount_paid=Decimal("0.00"),
        outstanding_balance=subtotal,
        due_date=reading.billing_period.due_date,
        status=Bill.Status.DRAFT,
        created_by=created_by,
    )

    if fixed_charge > Decimal("0.00"):
        BillItem.objects.create(
            bill=bill,
            description="Monthly/Period Fixed Service Charge",
            units=Decimal("1.00"),
            unit_rate=fixed_charge,
            amount=fixed_charge,
            slab=None,
        )

    for item in slab_items:
        BillItem.objects.create(
            bill=bill,
            description=item["description"],
            units=item["units"],
            unit_rate=item["unit_rate"],
            amount=item["amount"],
            slab=item["slab"],
        )

    log_action(
        created_by,
        "BILL_GENERATED",
        instance=bill,
        details={
            "bill_number": bill.bill_number,
            "customer": customer.customer_code,
            "consumption": str(bill.consumption),
            "total_amount": str(bill.total_amount),
        },
        request=request,
    )
    return bill


@transaction.atomic
def issue_bill(*, bill: Bill, issuer: User, request=None) -> Bill:
    """Issue a Draft bill to the customer and queue a notification."""
    if not (issuer.is_super_admin or issuer.is_billing_officer):
        raise PermissionDenied("Only Billing Officers or Super Administrators can issue bills.")

    bill = Bill.objects.select_for_update().get(pk=bill.pk)
    if bill.status != Bill.Status.DRAFT:
        raise ValidationError(f"Only DRAFT bills can be issued (current status: {bill.status}).")

    bill.status = Bill.Status.ISSUED if bill.outstanding_balance > Decimal("0.00") else Bill.Status.PAID
    bill.issue_date = timezone.localdate()
    bill.issued_by = issuer
    bill.save(update_fields=["status", "issue_date", "issued_by", "updated_at"])

    log_action(
        issuer,
        "BILL_ISSUED",
        instance=bill,
        details={"bill_number": bill.bill_number, "total_amount": str(bill.total_amount)},
        request=request,
    )

    # Notify customer via notifications service if available
    try:
        from notifications.services import notify_bill_issued

        notify_bill_issued(bill)
    except Exception:
        pass

    return bill


@transaction.atomic
def adjust_bill(*, bill: Bill, adjustment_amount: Decimal, reason: str, actor: User, request=None) -> Bill:
    """Adjust an unpaid/partially paid bill with an explicit audit reason."""
    if not (actor.is_super_admin or actor.is_billing_officer):
        raise PermissionDenied("Only Billing Officers or Super Administrators can adjust bills.")

    if not reason.strip():
        raise ValidationError("An adjustment reason is required.")

    bill = Bill.objects.select_for_update().get(pk=bill.pk)
    if bill.status in (Bill.Status.CANCELLED, Bill.Status.PAID):
        raise ValidationError(f"Cannot adjust a bill with status {bill.status}.")

    new_total = _quantize(bill.subtotal + adjustment_amount)
    if new_total < bill.amount_paid:
        raise ValidationError("Adjusted total cannot be less than the amount already paid.")

    bill.adjustment_amount = _quantize(adjustment_amount)
    bill.adjustment_reason = reason.strip()
    bill.total_amount = new_total
    bill.outstanding_balance = _quantize(new_total - bill.amount_paid)
    if bill.outstanding_balance == Decimal("0.00") and bill.status != Bill.Status.DRAFT:
        bill.status = Bill.Status.PAID
    bill.save(
        update_fields=[
            "adjustment_amount",
            "adjustment_reason",
            "total_amount",
            "outstanding_balance",
            "status",
            "updated_at",
        ]
    )

    log_action(
        actor,
        "BILL_ADJUSTED",
        instance=bill,
        details={
            "bill_number": bill.bill_number,
            "adjustment_amount": str(bill.adjustment_amount),
            "new_total": str(bill.total_amount),
            "reason": bill.adjustment_reason,
        },
        request=request,
    )
    return bill


@transaction.atomic
def cancel_bill(*, bill: Bill, reason: str, actor: User, request=None) -> Bill:
    """Cancel a bill without deleting it; disallow if payments are allocated."""
    if not (actor.is_super_admin or actor.is_billing_officer):
        raise PermissionDenied("Only Billing Officers or Super Administrators can cancel bills.")

    if not reason.strip():
        raise ValidationError("A cancellation reason is required.")

    bill = Bill.objects.select_for_update().get(pk=bill.pk)
    if bill.status == Bill.Status.CANCELLED:
        raise ValidationError("Bill is already cancelled.")
    if bill.amount_paid > Decimal("0.00"):
        raise ValidationError("Cannot cancel a bill that has allocated payments. Reverse payments first.")

    bill.status = Bill.Status.CANCELLED
    bill.cancellation_reason = reason.strip()
    bill.outstanding_balance = Decimal("0.00")
    bill.save(update_fields=["status", "cancellation_reason", "outstanding_balance", "updated_at"])

    log_action(
        actor,
        "BILL_CANCELLED",
        instance=bill,
        details={"bill_number": bill.bill_number, "reason": bill.cancellation_reason},
        request=request,
    )
    return bill
