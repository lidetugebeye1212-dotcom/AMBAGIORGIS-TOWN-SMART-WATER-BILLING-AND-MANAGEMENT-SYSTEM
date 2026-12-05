import logging
from asgiref.sync import sync_to_async
from django.core.exceptions import ValidationError
from telegram import Update
from telegram.ext import (
    Application,
    CommandHandler,
    ContextTypes,
    ConversationHandler,
    MessageHandler,
    filters,
)

from billing.models import Bill
from complaints.models import Complaint
from complaints.services import submit_complaint
from .i18n import msg
from .services import (
    get_customer_by_telegram_id,
    get_latest_bill_for_customer,
    get_recent_payments_for_customer,
    get_recent_readings_for_customer,
    verify_and_link_telegram,
)

logger = logging.getLogger(__name__)

REGISTER_INPUT = 1
COMPLAINT_CATEGORY, COMPLAINT_DESC = 2, 3


async def start_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(msg("welcome"), parse_mode="Markdown")


async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(msg("help"), parse_mode="Markdown")


async def register_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(msg("register_prompt"), parse_mode="Markdown")
    return REGISTER_INPUT


async def register_receive(update: Update, context: ContextTypes.DEFAULT_TYPE):
    parts = (update.message.text or "").strip().split()
    if len(parts) != 2:
        await update.message.reply_text(msg("register_invalid_format"), parse_mode="Markdown")
        return REGISTER_INPUT

    customer_code, otp_code = parts[0], parts[1]
    tg_user = update.effective_user
    try:
        account = await sync_to_async(verify_and_link_telegram)(
            telegram_user_id=tg_user.id,
            telegram_username=tg_user.username or "",
            customer_code=customer_code,
            otp_code=otp_code,
        )
        await update.message.reply_text(
            msg("register_success", name=account.customer.full_name, code=account.customer.customer_code),
            parse_mode="Markdown",
        )
        return ConversationHandler.END
    except ValidationError as exc:
        await update.message.reply_text(f"Registration failed: {exc.message}")
        return ConversationHandler.END
    except Exception:
        logger.exception("Unexpected error during Telegram registration")
        await update.message.reply_text("An error occurred during registration. Please try again later.")
        return ConversationHandler.END


async def cancel_conv(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Operation cancelled.")
    return ConversationHandler.END


async def mybill_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    customer = await sync_to_async(get_customer_by_telegram_id)(update.effective_user.id)
    if not customer:
        await update.message.reply_text(msg("not_linked"))
        return

    bill = await sync_to_async(get_latest_bill_for_customer)(customer)
    if not bill:
        await update.message.reply_text(f"Customer: {customer.full_name} ({customer.customer_code})\nNo bills found yet.")
        return

    text = (
        f"*Latest Water Bill*\n"
        f"Customer: {customer.full_name} ({customer.customer_code})\n"
        f"Bill Number: `{bill.bill_number}`\n"
        f"Period: {bill.billing_period.name}\n"
        f"Consumption: {bill.consumption} m3\n"
        f"Total Amount: {bill.total_amount} ETB\n"
        f"Amount Paid: {bill.amount_paid} ETB\n"
        f"Outstanding Balance: *{bill.outstanding_balance} ETB*\n"
        f"Due Date: {bill.due_date}\n"
        f"Status: *{bill.get_status_display()}*"
    )
    await update.message.reply_text(text, parse_mode="Markdown")


async def usage_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    customer = await sync_to_async(get_customer_by_telegram_id)(update.effective_user.id)
    if not customer:
        await update.message.reply_text(msg("not_linked"))
        return

    readings = await sync_to_async(list)(await sync_to_async(get_recent_readings_for_customer)(customer))
    if not readings:
        await update.message.reply_text("No approved meter readings found for your account yet.")
        return

    lines = ["*Recent Water Consumption*"]
    for r in readings:
        lines.append(
            f"- {r.billing_period.name} ({r.reading_date}): {r.previous_reading} -> {r.current_reading} = *{r.consumption} m3*"
        )
    await update.message.reply_text("\n".join(lines), parse_mode="Markdown")


async def payment_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    customer = await sync_to_async(get_customer_by_telegram_id)(update.effective_user.id)
    if not customer:
        await update.message.reply_text(msg("not_linked"))
        return

    txs = await sync_to_async(list)(await sync_to_async(get_recent_payments_for_customer)(customer, 3))
    lines = [msg("payment_instructions"), "\n*Recent Bank Payments*"]
    if not txs:
        lines.append("No bank transactions recorded yet.")
    else:
        for tx in txs:
            lines.append(
                f"- {tx.bank_name} `{tx.transaction_reference}`: {tx.amount} ETB ({tx.get_status_display()})"
            )
    await update.message.reply_text("\n".join(lines), parse_mode="Markdown")


async def history_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    customer = await sync_to_async(get_customer_by_telegram_id)(update.effective_user.id)
    if not customer:
        await update.message.reply_text(msg("not_linked"))
        return

    bills = await sync_to_async(list)(
        Bill.objects.filter(customer=customer).exclude(status=Bill.Status.CANCELLED).order_by("-created_at")[:5]
    )
    txs = await sync_to_async(list)(await sync_to_async(get_recent_payments_for_customer)(customer, 5))

    lines = ["*Previous Bills*"]
    if not bills:
        lines.append("No bills found.")
    else:
        for b in bills:
            lines.append(f"- `{b.bill_number}`: {b.total_amount} ETB | Paid: {b.amount_paid} ETB ({b.get_status_display()})")

    lines.append("\n*Payment History*")
    if not txs:
        lines.append("No payments found.")
    else:
        for tx in txs:
            lines.append(f"- {tx.transaction_date}: {tx.amount} ETB via {tx.bank_name} ({tx.get_status_display()})")

    await update.message.reply_text("\n".join(lines), parse_mode="Markdown")


async def complaint_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    customer = await sync_to_async(get_customer_by_telegram_id)(update.effective_user.id)
    if not customer:
        await update.message.reply_text(msg("not_linked"))
        return ConversationHandler.END

    categories = "\n".join(f"`{c.value}` - {c.label}" for c in Complaint.Category)
    await update.message.reply_text(
        f"Please reply with one of the complaint categories:\n{categories}\n\nOr send /cancel to abort.",
        parse_mode="Markdown",
    )
    return COMPLAINT_CATEGORY


async def complaint_category(update: Update, context: ContextTypes.DEFAULT_TYPE):
    cat = (update.message.text or "").strip().upper()
    if cat not in Complaint.Category.values:
        await update.message.reply_text("Invalid category. Please enter a valid category code (e.g. `LEAKAGE`).", parse_mode="Markdown")
        return COMPLAINT_CATEGORY
    context.user_data["complaint_category"] = cat
    await update.message.reply_text("Please describe your complaint in detail:")
    return COMPLAINT_DESC


async def complaint_desc(update: Update, context: ContextTypes.DEFAULT_TYPE):
    customer = await sync_to_async(get_customer_by_telegram_id)(update.effective_user.id)
    if not customer:
        await update.message.reply_text(msg("not_linked"))
        return ConversationHandler.END

    desc = (update.message.text or "").strip()
    cat = context.user_data.get("complaint_category", Complaint.Category.OTHER)
    try:
        comp = await sync_to_async(submit_complaint)(
            customer=customer, category=cat, description=desc
        )
        await update.message.reply_text(
            f"Complaint submitted!\nComplaint Number: `{comp.complaint_number}`\nStatus: *{comp.get_status_display()}*",
            parse_mode="Markdown",
        )
    except ValidationError as exc:
        await update.message.reply_text(f"Could not submit complaint: {exc.message}")
    return ConversationHandler.END


async def unknown_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Unknown command. Type /help to see available commands.")


def build_application(token: str) -> Application:
    app = Application.builder().token(token).build()

    register_conv = ConversationHandler(
        entry_points=[CommandHandler("register", register_start)],
        states={REGISTER_INPUT: [MessageHandler(filters.TEXT & ~filters.COMMAND, register_receive)]},
        fallbacks=[CommandHandler("cancel", cancel_conv)],
    )
    complaint_conv = ConversationHandler(
        entry_points=[CommandHandler("complaint", complaint_start)],
        states={
            COMPLAINT_CATEGORY: [MessageHandler(filters.TEXT & ~filters.COMMAND, complaint_category)],
            COMPLAINT_DESC: [MessageHandler(filters.TEXT & ~filters.COMMAND, complaint_desc)],
        },
        fallbacks=[CommandHandler("cancel", cancel_conv)],
    )

    app.add_handler(CommandHandler("start", start_cmd))
    app.add_handler(CommandHandler("help", help_cmd))
    app.add_handler(register_conv)
    app.add_handler(CommandHandler("mybill", mybill_cmd))
    app.add_handler(CommandHandler("usage", usage_cmd))
    app.add_handler(CommandHandler("payment", payment_cmd))
    app.add_handler(CommandHandler("history", history_cmd))
    app.add_handler(complaint_conv)
    app.add_handler(MessageHandler(filters.COMMAND, unknown_cmd))
    return app
