import logging
from django.conf import settings
from django.core.exceptions import PermissionDenied
from django.db import IntegrityError
from django.utils import timezone

from accounts.models import User
from audit.services import log_action
from customers.models import Customer
from .models import Notification

logger = logging.getLogger(__name__)


def deliver_notification_sync(notification: Notification) -> Notification:
    """Deliver a notification via Telegram Bot API if customer has a verified Telegram account."""
    if not notification.customer_id:
        return notification

    tg_account = getattr(notification.customer, "telegram_account", None)
    if not tg_account or not tg_account.is_verified:
        notification.status = Notification.Status.SKIPPED_UNVERIFIED
        notification.save(update_fields=["status"])
        return notification

    token = getattr(settings, "TELEGRAM_BOT_TOKEN", "")
    if not token:
        notification.status = Notification.Status.PENDING
        notification.error_message = "TELEGRAM_BOT_TOKEN is not configured."
        notification.save(update_fields=["status", "error_message"])
        return notification

    try:
        import asyncio
        from telegram import Bot

        async def _send():
            bot = Bot(token=token)
            await bot.send_message(
                chat_id=tg_account.telegram_user_id,
                text=f"*{notification.title}*\n\n{notification.message}",
                parse_mode="Markdown",
            )

        asyncio.run(_send())
        notification.status = Notification.Status.SENT
        notification.sent_at = timezone.now()
        notification.error_message = ""
        notification.save(update_fields=["status", "sent_at", "error_message"])
    except Exception as exc:
        logger.warning("Failed sending Telegram notification %s: %s", notification.pk, exc)
        notification.status = Notification.Status.FAILED
        notification.error_message = str(exc)[:500]
        notification.save(update_fields=["status", "error_message"])
    return notification


def queue_customer_notification(
    *,
    customer: Customer,
    notification_type: str,
    title: str,
    message: str,
    dedup_key: str | None = None,
    created_by=None,
) -> Notification | None:
    """Create a deduplicated notification; never send sensitive data to unverified Telegram."""
    if dedup_key and Notification.objects.filter(dedup_key=dedup_key).exists():
        return None

    tg_account = getattr(customer, "telegram_account", None)
    initial_status = (
        Notification.Status.PENDING
        if (tg_account and tg_account.is_verified)
        else Notification.Status.SKIPPED_UNVERIFIED
    )

    try:
        notif = Notification.objects.create(
            customer=customer,
            notification_type=notification_type,
            title=title,
            message=message,
            dedup_key=dedup_key,
            status=initial_status,
            created_by=created_by,
        )
    except IntegrityError:
        return None

    if initial_status == Notification.Status.PENDING and getattr(settings, "TELEGRAM_BOT_TOKEN", ""):
        try:
            from .tasks import send_telegram_notification_task

            send_telegram_notification_task.delay(notif.pk)
        except Exception:
            # Fallback to synchronous delivery when Celery broker is not running
            deliver_notification_sync(notif)

    return notif


def notify_bill_issued(bill) -> Notification | None:
    return queue_customer_notification(
        customer=bill.customer,
        notification_type=Notification.Type.BILL_ISSUED,
        title="New Water Bill Issued",
        message=(
            f"Bill Number: {bill.bill_number}\n"
            f"Period: {bill.billing_period.name}\n"
            f"Consumption: {bill.consumption} m3\n"
            f"Total Amount: {bill.total_amount} ETB\n"
            f"Due Date: {bill.due_date}"
        ),
        dedup_key=f"bill_issued:{bill.pk}",
    )


def notify_payment_verified(tx) -> Notification | None:
    return queue_customer_notification(
        customer=tx.customer,
        notification_type=Notification.Type.PAYMENT_VERIFIED,
        title="Payment Verified",
        message=(
            f"Bank: {tx.bank_name}\n"
            f"Reference: {tx.transaction_reference}\n"
            f"Amount: {tx.amount} ETB\n"
            f"Status: Verified"
        ),
        dedup_key=f"payment_verified:{tx.pk}",
    )


def notify_payment_rejected(tx) -> Notification | None:
    return queue_customer_notification(
        customer=tx.customer,
        notification_type=Notification.Type.PAYMENT_REJECTED,
        title="Payment Rejected",
        message=(
            f"Bank: {tx.bank_name}\n"
            f"Reference: {tx.transaction_reference}\n"
            f"Reason: {tx.rejection_reason}"
        ),
        dedup_key=f"payment_rejected:{tx.pk}",
    )


def notify_complaint_updated(complaint) -> Notification | None:
    return queue_customer_notification(
        customer=complaint.customer,
        notification_type=Notification.Type.COMPLAINT_UPDATED,
        title="Complaint Status Updated",
        message=(
            f"Complaint: {complaint.complaint_number}\n"
            f"New Status: {complaint.get_status_display()}\n"
            f"Notes: {complaint.resolution_notes or 'No additional notes.'}"
        ),
        dedup_key=f"complaint_status:{complaint.pk}:{complaint.status}:{int(complaint.updated_at.timestamp())}",
    )


def send_announcement(*, title: str, message: str, actor: User, category: str = "", request=None) -> int:
    if not actor.is_super_admin:
        raise PermissionDenied("Only Super Administrators can send water-office announcements.")

    qs = Customer.objects.filter(status=Customer.Status.ACTIVE)
    if category:
        qs = qs.filter(category=category)

    count = 0
    for customer in qs:
        notif = queue_customer_notification(
            customer=customer,
            notification_type=Notification.Type.ANNOUNCEMENT,
            title=title,
            message=message,
            created_by=actor,
        )
        if notif:
            count += 1

    log_action(
        actor,
        "ANNOUNCEMENT_SENT",
        model_name="Notification",
        details={"title": title, "category": category or "ALL", "recipients": count},
        request=request,
    )
    return count
