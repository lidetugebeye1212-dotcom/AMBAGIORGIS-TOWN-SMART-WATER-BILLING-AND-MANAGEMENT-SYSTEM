from datetime import timedelta
from django.utils import timezone

try:
    from celery import shared_task
except ImportError:
    def shared_task(fn):
        return fn

from billing.models import Bill
from .models import Notification
from .services import deliver_notification_sync, queue_customer_notification


@shared_task
def send_telegram_notification_task(notification_id: int):
    notif = Notification.objects.select_related("customer", "customer__telegram_account").filter(pk=notification_id).first()
    if notif and notif.status == Notification.Status.PENDING:
        deliver_notification_sync(notif)


@shared_task
def send_due_date_reminders_task():
    """Send upcoming due-date reminders (3 days before due date)."""
    target_date = timezone.localdate() + timedelta(days=3)
    bills = Bill.objects.filter(
        status__in=[Bill.Status.ISSUED, Bill.Status.PARTIALLY_PAID],
        due_date=target_date,
    ).select_related("customer")
    for bill in bills:
        queue_customer_notification(
            customer=bill.customer,
            notification_type=Notification.Type.DUE_REMINDER,
            title="Upcoming Water Bill Due Date",
            message=(
                f"Reminder: Bill {bill.bill_number} has an outstanding balance of "
                f"{bill.outstanding_balance} ETB due on {bill.due_date}."
            ),
            dedup_key=f"due_reminder:{bill.pk}:{bill.due_date}",
        )


@shared_task
def send_overdue_bill_notices_task():
    """Mark overdue bills and notify customers."""
    today = timezone.localdate()
    bills = Bill.objects.filter(
        status__in=[Bill.Status.ISSUED, Bill.Status.PARTIALLY_PAID],
        due_date__lt=today,
    ).select_related("customer")
    for bill in bills:
        bill.status = Bill.Status.OVERDUE
        bill.save(update_fields=["status", "updated_at"])
        queue_customer_notification(
            customer=bill.customer,
            notification_type=Notification.Type.OVERDUE,
            title="Overdue Water Bill Notice",
            message=(
                f"Bill {bill.bill_number} is now OVERDUE (due {bill.due_date}). "
                f"Outstanding balance: {bill.outstanding_balance} ETB."
            ),
            dedup_key=f"overdue_notice:{bill.pk}",
        )
