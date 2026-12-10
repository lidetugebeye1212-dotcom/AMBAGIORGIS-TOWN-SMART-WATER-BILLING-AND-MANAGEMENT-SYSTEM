
import secrets
from datetime import timedelta

from django.contrib.auth.hashers import check_password, make_password
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from accounts.models import SystemSetting
from audit.services import log_action
from billing.models import Bill
from complaints.models import Complaint
from customers.models import Customer
from meters.models import MeterReading
from payments.models import BankTransaction

from .models import (
    TelegramAccount,
    TelegramLanguagePreference,
    TelegramLinkingOTP,
)


def generate_linking_otp(*, customer: Customer, actor=None, request=None) -> str:
    """Generate a six-digit OTP for linking a customer's Telegram account."""
    code = f"{secrets.randbelow(1000000):06d}"
    expiry_minutes = SystemSetting.get_solo().otp_expiry_minutes

    TelegramLinkingOTP.objects.create(
        customer=customer,
        otp_hash=make_password(code),
        expires_at=timezone.now() + timedelta(minutes=expiry_minutes),
        created_by=actor,
    )

    log_action(
        actor,
        "TELEGRAM_OTP_GENERATED",
        instance=customer,
        details={
            "customer_code": customer.customer_code,
            "expiry_minutes": expiry_minutes,
        },
        request=request,
    )
    return code


@transaction.atomic
def verify_and_link_telegram(
    *,
    telegram_user_id: int,
    telegram_username: str,
    customer_code: str,
    otp_code: str,
) -> TelegramAccount:
    """Verify OTP and securely link a Telegram user to a customer."""

    customer = Customer.objects.filter(
        customer_code__iexact=customer_code.strip(),
        status=Customer.Status.ACTIVE,
    ).first()

    if not customer:
        raise ValidationError(
            "Invalid customer ID or inactive customer account."
        )

    allow_multi = SystemSetting.get_solo().allow_multi_customer_telegram

    if not allow_multi:
        existing_for_tg = TelegramAccount.objects.filter(
            telegram_user_id=telegram_user_id,
            is_verified=True,
        ).exclude(customer=customer)

        if existing_for_tg.exists():
            raise ValidationError(
                "This Telegram account is already linked to another customer account."
            )

    if TelegramAccount.objects.filter(
        customer=customer,
        is_verified=True,
    ).exclude(telegram_user_id=telegram_user_id).exists():
        raise ValidationError(
            "This customer account is already linked to another Telegram account."
        )

    now = timezone.now()

    otp_records = TelegramLinkingOTP.objects.select_for_update().filter(
        customer=customer,
        used_at__isnull=True,
        expires_at__gt=now,
    ).order_by("-created_at")

    matched_otp = None

    for otp in otp_records:
        if check_password(otp_code.strip(), otp.otp_hash):
            matched_otp = otp
            break

    if not matched_otp:
        raise ValidationError("Invalid or expired OTP code.")

    matched_otp.used_at = now
    matched_otp.save(update_fields=["used_at"])

    # Preserve the language selected before customer linking.
    preference = TelegramLanguagePreference.objects.filter(
        telegram_user_id=telegram_user_id
    ).first()

    selected_language = (
        preference.language
        if preference
        else TelegramAccount.Language.ENGLISH
    )

    account, _ = TelegramAccount.objects.update_or_create(
        customer=customer,
        defaults={
            "telegram_user_id": telegram_user_id,
            "telegram_username": (telegram_username or "")[:64],
            "is_verified": True,
            "language": selected_language,
        },
    )

    # Remove the temporary preference after transferring it.
    TelegramLanguagePreference.objects.filter(
        telegram_user_id=telegram_user_id
    ).delete()

    log_action(
        None,
        "TELEGRAM_ACCOUNT_LINKED",
        instance=account,
        details={
            "customer_code": customer.customer_code,
            "telegram_user_id": telegram_user_id,
        },
    )

    return account


def get_telegram_account_by_user_id(
    telegram_user_id: int,
) -> TelegramAccount | None:
    return (
        TelegramAccount.objects.select_related("customer")
        .filter(
            telegram_user_id=telegram_user_id,
            is_verified=True,
            customer__status=Customer.Status.ACTIVE,
        )
        .first()
    )


def get_customer_by_telegram_id(telegram_user_id: int) -> Customer | None:
    """Identify a customer strictly from their verified Telegram user ID."""
    account = get_telegram_account_by_user_id(telegram_user_id)
    return account.customer if account else None


def get_customer_language(telegram_user_id: int) -> str:
    """Get saved language for either linked or unlinked Telegram users."""

    account = get_telegram_account_by_user_id(telegram_user_id)

    if account:
        return account.language

    preference = TelegramLanguagePreference.objects.filter(
        telegram_user_id=telegram_user_id
    ).first()

    if preference:
        return preference.language

    return TelegramAccount.Language.ENGLISH


@transaction.atomic
def set_customer_language(telegram_user_id: int, language: str) -> bool:
    """Save language before or after customer account linking."""

    allowed_languages = (
        TelegramAccount.Language.ENGLISH,
        TelegramAccount.Language.AMHARIC,
    )

    if language not in allowed_languages:
        return False

    account = TelegramAccount.objects.filter(
        telegram_user_id=telegram_user_id,
        is_verified=True,
    ).first()

    if account:
        account.language = language
        account.save(update_fields=["language"])
    else:
        TelegramLanguagePreference.objects.update_or_create(
            telegram_user_id=telegram_user_id,
            defaults={"language": language},
        )

    return True


def get_latest_bill_for_customer(customer: Customer) -> Bill | None:
    return (
        Bill.objects.filter(customer=customer)
        .exclude(status=Bill.Status.CANCELLED)
        .select_related("billing_period", "meter")
        .order_by("-created_at")
        .first()
    )


def get_recent_readings_for_customer(customer: Customer, limit: int = 5):
    return list(
        MeterReading.objects.filter(
            meter__customer=customer,
            status=MeterReading.Status.APPROVED,
        )
        .select_related("meter", "billing_period")
        .order_by("-reading_date", "-id")[:limit]
    )


def get_recent_payments_for_customer(customer: Customer, limit: int = 5):
    return list(
        BankTransaction.objects.filter(customer=customer)
        .order_by("-transaction_date", "-id")[:limit]
    )


def get_recent_complaints_for_customer(customer: Customer, limit: int = 5):
    return list(
        Complaint.objects.filter(customer=customer)
        .order_by("-created_at")[:limit]
    )
