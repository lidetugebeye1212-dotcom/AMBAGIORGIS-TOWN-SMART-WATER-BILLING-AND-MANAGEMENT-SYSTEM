import logging
from asgiref.sync import sync_to_async
from django.core.exceptions import ValidationError
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import (
    Application,
    CallbackQueryHandler,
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


def _menu_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton("🧾 My bill", callback_data="mybill"),
                InlineKeyboardButton("💧 Water usage", callback_data="usage"),
            ],
            [
                InlineKeyboardButton("💳 Payments", callback_data="payment"),
                InlineKeyboardButton("📚 History", callback_data="history"),
            ],
            [
                InlineKeyboardButton("🔗 Link account", callback_data="register"),
                InlineKeyboardButton("📝 Complaint", callback_data="complaint"),
            ],
            [InlineKeyboardButton("❔ Help", callback_data="help")],
        ]
    )


def _cancel_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [[InlineKeyboardButton("✖ Cancel", callback_data="cancel")]]
    )


def _link_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [[InlineKeyboardButton("🔗 Link account", callback_data="register")]]
    )


async def start_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.effective_message.reply_text(
        msg("welcome"), parse_mode="Markdown", reply_markup=_menu_keyboard()
    )


async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.effective_message.reply_text(
        msg("help"), parse_mode="Markdown", reply_markup=_menu_keyboard()
    )


async def register_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.callback_query:
        await update.callback_query.answer()
    await update.effective_message.reply_text(
        msg("register_prompt"),
        parse_mode="Markdown",
        reply_markup=_cancel_keyboard(),
    )
    return REGISTER_INPUT


async def register_receive(update: Update, context: ContextTypes.DEFAULT_TYPE):
    parts = (update.effective_message.text or "").strip().split()
    if len(parts) != 2:
        await update.effective_message.reply_text(
            msg("register_invalid_format"),
            parse_mode="Markdown",
            reply_markup=_cancel_keyboard(),
        )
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
        await update.effective_message.reply_text(
            msg("register_success", name=account.customer.full_name, code=account.customer.customer_code),
            parse_mode="Markdown",
        )
        return ConversationHandler.END
    except ValidationError as exc:
        await update.effective_message.reply_text(
            f"⚠️ *Could not link account*\n\n{exc.message}",
            parse_mode="Markdown",
        )
        return ConversationHandler.END
    except Exception:
        logger.exception("Unexpected error during Telegram registration")
        await update.effective_message.reply_text(
            "⚠️ We couldn't complete registration right now. Please try again later."
        )
        return ConversationHandler.END


async def cancel_conv(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.callback_query:
        await update.callback_query.answer()
    await update.effective_message.reply_text(
        "✖️ *Cancelled.* Send /start to choose another service.",
        parse_mode="Markdown",
    )
    return ConversationHandler.END


async def mybill_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    customer = await sync_to_async(get_customer_by_telegram_id)(update.effective_user.id)
    if not customer:
        await update.effective_message.reply_text(
            msg("not_linked"), parse_mode="Markdown", reply_markup=_link_keyboard()
        )
        return

    bill = await sync_to_async(get_latest_bill_for_customer)(customer)
    if not bill:
        await update.effective_message.reply_text(
            f"🧾 *No bills found yet*\n\nCustomer: {customer.full_name} ({customer.customer_code})",
            parse_mode="Markdown",
        )
        return

    text = (
        f"🧾 *YOUR LATEST WATER BILL*\n\n"
        f"👤 {customer.full_name} · `{customer.customer_code}`\n"
        f"🔖 Bill: `{bill.bill_number}`\n"
        f"📅 Period: {bill.billing_period.name}\n"
        f"💧 Usage: {bill.consumption} m³\n\n"
        f"💰 Total: *{bill.total_amount} ETB*\n"
        f"✅ Paid: {bill.amount_paid} ETB\n"
        f"📌 Balance: *{bill.outstanding_balance} ETB*\n"
        f"⏰ Due: {bill.due_date}\n"
        f"Status: *{bill.get_status_display()}*"
    )
    await update.effective_message.reply_text(text, parse_mode="Markdown")


async def usage_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    customer = await sync_to_async(get_customer_by_telegram_id)(update.effective_user.id)
    if not customer:
        await update.effective_message.reply_text(
            msg("not_linked"), parse_mode="Markdown", reply_markup=_link_keyboard()
        )
        return

    readings = await sync_to_async(list)(await sync_to_async(get_recent_readings_for_customer)(customer))
    if not readings:
        await update.effective_message.reply_text(
            "💧 No approved meter readings are available yet.",
        )
        return

    lines = ["💧 *RECENT WATER USAGE*"]
    for r in readings:
        lines.append(
            f"• *{r.billing_period.name}* · {r.reading_date}\n"
            f"  {r.previous_reading} → {r.current_reading} = *{r.consumption} m³*"
        )
    await update.effective_message.reply_text("\n\n".join(lines), parse_mode="Markdown")


async def payment_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    customer = await sync_to_async(get_customer_by_telegram_id)(update.effective_user.id)
    if not customer:
        await update.effective_message.reply_text(
            msg("not_linked"), parse_mode="Markdown", reply_markup=_link_keyboard()
        )
        return

    txs = await sync_to_async(list)(await sync_to_async(get_recent_payments_for_customer)(customer, 3))
    lines = [msg("payment_instructions"), "\n\n📄 *RECENT PAYMENTS*"]
    if not txs:
        lines.append("No bank payments have been recorded yet.")
    else:
        for tx in txs:
            lines.append(
                f"• *{tx.bank_name}* · `{tx.transaction_reference}`\n"
                f"  {tx.amount} ETB · {tx.get_status_display()}"
            )
    await update.effective_message.reply_text("\n".join(lines), parse_mode="Markdown")


async def history_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    customer = await sync_to_async(get_customer_by_telegram_id)(update.effective_user.id)
    if not customer:
        await update.effective_message.reply_text(
            msg("not_linked"), parse_mode="Markdown", reply_markup=_link_keyboard()
        )
        return

    bills = await sync_to_async(list)(
        Bill.objects.filter(customer=customer).exclude(status=Bill.Status.CANCELLED).order_by("-created_at")[:5]
    )
    txs = await sync_to_async(list)(await sync_to_async(get_recent_payments_for_customer)(customer, 5))

    lines = ["📚 *BILL HISTORY*"]
    if not bills:
        lines.append("No bills found.")
    else:
        for b in bills:
            lines.append(
                f"• `{b.bill_number}` · {b.total_amount} ETB\n"
                f"  Paid {b.amount_paid} ETB · {b.get_status_display()}"
            )

    lines.append("\n💳 *PAYMENT HISTORY*")
    if not txs:
        lines.append("No payments found.")
    else:
        for tx in txs:
            lines.append(
                f"• {tx.transaction_date} · {tx.amount} ETB\n"
                f"  {tx.bank_name} · {tx.get_status_display()}"
            )

    await update.effective_message.reply_text("\n".join(lines), parse_mode="Markdown")


async def complaint_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    customer = await sync_to_async(get_customer_by_telegram_id)(update.effective_user.id)
    if not customer:
        await update.effective_message.reply_text(
            msg("not_linked"), parse_mode="Markdown", reply_markup=_link_keyboard()
        )
        return ConversationHandler.END

    if update.callback_query:
        await update.callback_query.answer()
    category_buttons = [
        InlineKeyboardButton(
            f"💧 {category.label}",
            callback_data=f"complaint_category:{category.value}",
        )
        for category in Complaint.Category
    ]
    rows = [
        category_buttons[index:index + 2]
        for index in range(0, len(category_buttons), 2)
    ]
    rows.append([InlineKeyboardButton("✖ Cancel", callback_data="cancel")])
    await update.effective_message.reply_text(
        "📝 *What can we help with?*\n\nChoose a complaint category:",
        parse_mode="Markdown",
        reply_markup=InlineKeyboardMarkup(rows),
    )
    return COMPLAINT_CATEGORY


async def complaint_category(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.callback_query:
        await update.callback_query.answer()
        cat = update.callback_query.data.split(":", 1)[1].strip().upper()
    else:
        cat = (update.effective_message.text or "").strip().upper()
    if cat not in Complaint.Category.values:
        await update.effective_message.reply_text(
            "⚠️ Please choose a category button or enter a valid category code (for example `LEAKAGE`).",
            parse_mode="Markdown",
            reply_markup=_cancel_keyboard(),
        )
        return COMPLAINT_CATEGORY
    context.user_data["complaint_category"] = cat
    await update.effective_message.reply_text(
        "✍️ *Please describe the issue*\n\n"
        "Include the location and any useful details. Our staff will review your report.",
        parse_mode="Markdown",
        reply_markup=_cancel_keyboard(),
    )
    return COMPLAINT_DESC


async def complaint_desc(update: Update, context: ContextTypes.DEFAULT_TYPE):
    customer = await sync_to_async(get_customer_by_telegram_id)(update.effective_user.id)
    if not customer:
        await update.effective_message.reply_text(
            msg("not_linked"), parse_mode="Markdown", reply_markup=_link_keyboard()
        )
        return ConversationHandler.END

    desc = (update.effective_message.text or "").strip()
    cat = context.user_data.get("complaint_category", Complaint.Category.OTHER)
    try:
        comp = await sync_to_async(submit_complaint)(
            customer=customer, category=cat, description=desc
        )
        await update.effective_message.reply_text(
            f"✅ *Complaint received*\n\n"
            f"Reference: `{comp.complaint_number}`\n"
            f"Status: *{comp.get_status_display()}*\n\n"
            "We’ll review it and update you when there’s progress.",
            parse_mode="Markdown",
        )
    except ValidationError as exc:
        await update.effective_message.reply_text(
            f"⚠️ Could not submit complaint: {exc.message}",
        )
    return ConversationHandler.END


async def unknown_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.effective_message.reply_text(
        "I don’t recognize that command. Type /help to see available services."
    )


async def menu_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    handlers = {
        "mybill": mybill_cmd,
        "usage": usage_cmd,
        "payment": payment_cmd,
        "history": history_cmd,
        "help": help_cmd,
    }
    handler = handlers.get(query.data)
    if handler:
        await handler(update, context)


def build_application(token: str) -> Application:
    app = Application.builder().token(token).build()

    register_conv = ConversationHandler(
        entry_points=[
            CommandHandler("register", register_start),
            CallbackQueryHandler(register_start, pattern="^register$"),
        ],
        states={REGISTER_INPUT: [MessageHandler(filters.TEXT & ~filters.COMMAND, register_receive)]},
        fallbacks=[
            CommandHandler("cancel", cancel_conv),
            CallbackQueryHandler(cancel_conv, pattern="^cancel$"),
        ],
    )
    complaint_conv = ConversationHandler(
        entry_points=[
            CommandHandler("complaint", complaint_start),
            CallbackQueryHandler(complaint_start, pattern="^complaint$"),
        ],
        states={
            COMPLAINT_CATEGORY: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, complaint_category),
                CallbackQueryHandler(complaint_category, pattern="^complaint_category:"),
            ],
            COMPLAINT_DESC: [MessageHandler(filters.TEXT & ~filters.COMMAND, complaint_desc)],
        },
        fallbacks=[
            CommandHandler("cancel", cancel_conv),
            CallbackQueryHandler(cancel_conv, pattern="^cancel$"),
        ],
    )

    app.add_handler(CommandHandler("start", start_cmd))
    app.add_handler(CommandHandler("help", help_cmd))
    app.add_handler(register_conv)
    app.add_handler(
        CallbackQueryHandler(
            menu_callback, pattern="^(mybill|usage|payment|history|help)$"
        )
    )
    app.add_handler(CommandHandler("mybill", mybill_cmd))
    app.add_handler(CommandHandler("usage", usage_cmd))
    app.add_handler(CommandHandler("payment", payment_cmd))
    app.add_handler(CommandHandler("history", history_cmd))
    app.add_handler(complaint_conv)
    app.add_handler(MessageHandler(filters.COMMAND, unknown_cmd))
    return app
