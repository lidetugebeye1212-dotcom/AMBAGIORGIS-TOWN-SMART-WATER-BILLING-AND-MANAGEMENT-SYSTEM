from decimal import Decimal
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.db.models import Avg
from django.utils import timezone

from accounts.models import SystemSetting, User
from audit.services import log_action
from .models import MeterReading, MeterReplacementHistory, WaterMeter


@transaction.atomic
def submit_meter_reading(
    *,
    meter: WaterMeter,
    billing_period,
    reading_date,
    current_reading: Decimal,
    submitted_by: User,
    remarks: str = "",
    photo=None,
    is_reset_or_replacement: bool = False,
    request=None,
) -> MeterReading:
    """Validate and submit a new meter reading."""
    if meter.status != WaterMeter.Status.ACTIVE:
        raise ValidationError(f"Cannot submit reading for meter with status {meter.get_status_display()}.")

    if billing_period.is_closed:
        raise ValidationError(f"Billing period {billing_period.code} is closed.")

    if current_reading < Decimal("0"):
        raise ValidationError("Current reading cannot be negative.")

    if MeterReading.objects.filter(
        meter=meter,
        billing_period=billing_period,
        status__in=[MeterReading.Status.PENDING, MeterReading.Status.APPROVED],
    ).exists():
        raise ValidationError(
            f"A pending or approved reading already exists for meter {meter.meter_number} in period {billing_period.code}."
        )

    previous_reading = meter.get_previous_reading_value()

    if current_reading < previous_reading and not is_reset_or_replacement:
        raise ValidationError(
            f"Current reading ({current_reading}) cannot be lower than previous reading ({previous_reading}) "
            "unless authorized as a meter reset/replacement."
        )

    consumption = (
        current_reading if is_reset_or_replacement and current_reading < previous_reading
        else current_reading - previous_reading
    )

    # Suspicious consumption check against historical average
    is_suspicious = False
    suspicious_reason = ""
    multiplier = SystemSetting.get_solo().suspicious_consumption_multiplier
    avg_consumption = (
        MeterReading.objects.filter(meter=meter, status=MeterReading.Status.APPROVED)
        .aggregate(avg=Avg("consumption"))
        .get("avg")
    )
    if avg_consumption and avg_consumption > Decimal("0") and consumption > (Decimal(str(avg_consumption)) * multiplier):
        is_suspicious = True
        suspicious_reason = (
            f"Consumption {consumption} m3 exceeds {multiplier}x historical average ({Decimal(str(avg_consumption)):.2f} m3)."
        )

    reading = MeterReading.objects.create(
        meter=meter,
        billing_period=billing_period,
        reading_date=reading_date,
        previous_reading=previous_reading,
        current_reading=current_reading,
        consumption=consumption,
        is_reset_or_replacement=is_reset_or_replacement,
        is_suspicious=is_suspicious,
        suspicious_reason=suspicious_reason,
        photo=photo,
        remarks=remarks,
        status=MeterReading.Status.PENDING,
        submitted_by=submitted_by,
    )

    log_action(
        submitted_by,
        "READING_SUBMITTED",
        instance=reading,
        details={
            "meter": meter.meter_number,
            "period": billing_period.code,
            "previous": str(previous_reading),
            "current": str(current_reading),
            "consumption": str(consumption),
            "is_suspicious": is_suspicious,
        },
        request=request,
    )
    return reading


@transaction.atomic
def approve_meter_reading(*, reading: MeterReading, approver: User, request=None) -> MeterReading:
    """Approve a pending meter reading after RBAC and separation-of-duties checks."""
    if not approver.can_approve_readings():
        raise PermissionDenied("You are not authorized to approve meter readings.")

    if reading.submitted_by_id == approver.id and not SystemSetting.get_solo().allow_reader_self_approval:
        if not approver.is_super_admin:
            raise PermissionDenied("Meter readers cannot approve their own submitted readings.")

    reading = MeterReading.objects.select_for_update().get(pk=reading.pk)
    if reading.status != MeterReading.Status.PENDING:
        raise ValidationError(f"Only pending readings can be approved (current status: {reading.status}).")

    reading.status = MeterReading.Status.APPROVED
    reading.approved_by = approver
    reading.approved_at = timezone.now()
    reading.save(update_fields=["status", "approved_by", "approved_at", "updated_at"])

    log_action(
        approver,
        "READING_APPROVED",
        instance=reading,
        details={"meter": reading.meter.meter_number, "consumption": str(reading.consumption)},
        request=request,
    )
    return reading


@transaction.atomic
def reject_meter_reading(*, reading: MeterReading, reviewer: User, reason: str, request=None) -> MeterReading:
    """Reject a pending meter reading with a mandatory reason."""
    if not reviewer.can_approve_readings():
        raise PermissionDenied("You are not authorized to reject meter readings.")

    if not reason.strip():
        raise ValidationError("A rejection reason is required.")

    reading = MeterReading.objects.select_for_update().get(pk=reading.pk)
    if reading.status != MeterReading.Status.PENDING:
        raise ValidationError(f"Only pending readings can be rejected (current status: {reading.status}).")

    reading.status = MeterReading.Status.REJECTED
    reading.approved_by = reviewer
    reading.approved_at = timezone.now()
    reading.rejection_reason = reason.strip()
    reading.save(update_fields=["status", "approved_by", "approved_at", "rejection_reason", "updated_at"])

    log_action(
        reviewer,
        "READING_REJECTED",
        instance=reading,
        details={"meter": reading.meter.meter_number, "reason": reading.rejection_reason},
        request=request,
    )
    return reading


@transaction.atomic
def replace_water_meter(
    *,
    old_meter: WaterMeter,
    new_meter_number: str,
    replacement_date,
    old_meter_final_reading: Decimal,
    new_meter_initial_reading: Decimal,
    reason: str,
    recorded_by: User,
    serial_number: str = "",
    request=None,
) -> MeterReplacementHistory:
    """Replace an existing water meter while preserving all historical data."""
    old_meter = WaterMeter.objects.select_for_update().get(pk=old_meter.pk)
    if old_meter.status == WaterMeter.Status.REPLACED:
        raise ValidationError("This meter has already been marked as replaced.")

    if old_meter_final_reading < Decimal("0") or new_meter_initial_reading < Decimal("0"):
        raise ValidationError("Readings cannot be negative.")

    if WaterMeter.objects.filter(meter_number=new_meter_number).exists():
        raise ValidationError(f"Meter number {new_meter_number} already exists.")

    old_meter.status = WaterMeter.Status.REPLACED
    old_meter.save(update_fields=["status", "updated_at"])

    new_meter = WaterMeter.objects.create(
        meter_number=new_meter_number,
        customer=old_meter.customer,
        installation_date=replacement_date,
        initial_reading=new_meter_initial_reading,
        status=WaterMeter.Status.ACTIVE,
        serial_number=serial_number,
        notes=f"Replacement for {old_meter.meter_number}: {reason}",
    )

    history = MeterReplacementHistory.objects.create(
        customer=old_meter.customer,
        old_meter=old_meter,
        new_meter=new_meter,
        replacement_date=replacement_date,
        old_meter_final_reading=old_meter_final_reading,
        new_meter_initial_reading=new_meter_initial_reading,
        reason=reason,
        recorded_by=recorded_by,
    )

    log_action(
        recorded_by,
        "METER_REPLACED",
        instance=history,
        details={
            "customer": old_meter.customer.customer_code,
            "old_meter": old_meter.meter_number,
            "new_meter": new_meter.meter_number,
            "old_final_reading": str(old_meter_final_reading),
            "new_initial_reading": str(new_meter_initial_reading),
        },
        request=request,
    )
    return history
