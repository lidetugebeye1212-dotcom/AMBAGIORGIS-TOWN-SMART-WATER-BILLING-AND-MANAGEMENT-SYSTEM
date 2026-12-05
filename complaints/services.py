from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction

from accounts.models import User
from audit.services import log_action
from .models import Complaint


@transaction.atomic
def submit_complaint(*, customer, category: str, description: str, actor=None, request=None) -> Complaint:
    if not description.strip():
        raise ValidationError("Complaint description is required.")
    if category not in Complaint.Category.values:
        raise ValidationError("Invalid complaint category.")

    complaint = Complaint.objects.create(
        customer=customer,
        category=category,
        description=description.strip(),
        status=Complaint.Status.SUBMITTED,
    )
    log_action(
        actor,
        "COMPLAINT_SUBMITTED",
        instance=complaint,
        details={"complaint_number": complaint.complaint_number, "category": category, "customer": customer.customer_code},
        request=request,
    )
    return complaint


@transaction.atomic
def update_complaint(
    *,
    complaint: Complaint,
    actor: User,
    status: str | None = None,
    assigned_to: User | None = None,
    resolution_notes: str | None = None,
    request=None,
) -> Complaint:
    if not (actor.is_super_admin or actor.is_billing_officer):
        raise PermissionDenied("Only Billing Officers or Super Administrators can manage complaints.")

    complaint = Complaint.objects.select_for_update().get(pk=complaint.pk)
    old_status = complaint.status

    if assigned_to is not None:
        complaint.assigned_to = assigned_to
        if complaint.status == Complaint.Status.SUBMITTED and not status:
            complaint.status = Complaint.Status.ASSIGNED

    if status:
        if status not in Complaint.Status.values:
            raise ValidationError("Invalid complaint status.")
        complaint.status = status

    if resolution_notes is not None:
        complaint.resolution_notes = resolution_notes.strip()

    complaint.save()

    log_action(
        actor,
        "COMPLAINT_UPDATED",
        instance=complaint,
        details={
            "complaint_number": complaint.complaint_number,
            "old_status": old_status,
            "new_status": complaint.status,
        },
        request=request,
    )

    if old_status != complaint.status:
        try:
            from notifications.services import notify_complaint_updated

            notify_complaint_updated(complaint)
        except Exception:
            pass

    return complaint
