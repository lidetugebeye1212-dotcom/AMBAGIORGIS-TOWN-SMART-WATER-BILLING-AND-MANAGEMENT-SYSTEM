
import logging

from asgiref.sync import sync_to_async
from django.core.exceptions import ValidationError

from telegram import (
    BotCommand,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Update,
)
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
    get_customer_language,
    get_latest_bill_for_customer,
    get_recent_complaints_for_customer,
    get_recent_payments_for_customer,
    get_recent_readings_for_customer,
    set_customer_language,
    verify_and_link_telegram,
)


logger = logging.getLogger(__name__)

REGISTER_INPUT = 1
COMPLAINT_CATEGORY, COMPLAINT_DESC = 2, 3


# ---------------------------------------------------------
# Language and keyboard helpers
# ---------------------------------------------------------

async def _get_lang(update: Update) -> str:
    user = update.effective_user

    if not user:
        return "en"

    return await sync_to_async(get_customer_language)(user.id)


def _menu_keyboard(lang="en"):
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton(
                msg("menu_mybill", lang),
                callback_data="mybill",
            ),
            InlineKeyboardButton(
                msg("menu_usage", lang),
                callback_data="usage",
            ),
        ],
        [
            InlineKeyboardButton(
                msg("menu_payment", lang),
                callback_data="payment",
            ),
            InlineKeyboardButton(
                msg("menu_history", lang),
                callback_data="history",
            ),
        ],
        [
            InlineKeyboardButton(
                msg("menu_register", lang),
                callback_data="register",
            ),
            InlineKeyboardButton(
                msg("menu_complaint", lang),
                callback_data="complaint",
            ),
        ],
        [
            InlineKeyboardButton(
                msg("menu_complaints", lang),
                callback_data="complaints",
            ),
            InlineKeyboardButton(
                msg("menu_language", lang),
                callback_data="language",
            ),
        ],
        [
            InlineKeyboardButton(
                msg("menu_help", lang),
                callback_data="help",
            ),
        ],
    ])


def _cancel_keyboard(lang="en"):
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton(
                msg("cancel", lang),
                callback_data="cancel",
            )
        ]
    ])


def _link_keyboard(lang="en"):
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton(
                msg("menu_register", lang),
                callback_data="register",
            )
        ]
    ])


def _language_keyboard(lang="en"):
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton(
                msg("language_english", lang),
                callback_data="lang:en",
            ),
            InlineKeyboardButton(
                msg("language_amharic", lang),
                callback_data="lang:am",
            ),
        ]
    ])


def _validation_error(exc):
    """Convert Django validation errors into readable text."""
    return "; ".join(getattr(exc, "messages", [str(exc)]))


def _category_label(category, lang):
    """Translate common complaint categories where possible."""

    translations = {
        "LEAKAGE": ("Water leakage", "የውሃ መፍሰስ"),
        "NO_WATER": ("No water supply", "የውሃ አቅርቦት መቋረጥ"),
        "LOW_PRESSURE": ("Low water pressure", "ዝቅተኛ የውሃ ግፊት"),
        "BILLING": ("Billing problem", "የሂሳብ ችግር"),
        "METER": ("Meter problem", "የቆጣሪ ችግር"),
        "WATER_QUALITY": ("Water quality", "የውሃ ጥራት"),
        "OTHER": ("Other", "ሌላ"),
    }

    value = str(category.value).upper()
    label = str(category.label)

    if value in translations:
        return translations[value][0 if lang == "en" else 1]

    return label


def _status_label(status, original_label, lang):
    """Translate common complaint and payment statuses."""

    translations = {
        "PENDING": ("Pending", "በመጠባበቅ ላይ"),
        "IN_PROGRESS": ("In progress", "በሂደት ላይ"),
        "RESOLVED": ("Resolved", "ተፈትቷል"),
        "CLOSED": ("Closed", "ተዘግቷል"),
        "REJECTED": ("Rejected", "ውድቅ ተደርጓል"),
        "APPROVED": ("Approved", "ጸድቋል"),
        "PAID": ("Paid", "ተከፍሏል"),
        "UNPAID": ("Unpaid", "አልተከፈለም"),
        "FAILED": ("Failed", "አልተሳካም"),
    }

    value = str(status).upper()

    if value in translations:
        return translations[value][0 if lang == "en" else 1]

    return original_label


# ---------------------------------------------------------
# Main commands
# ---------------------------------------------------------

async def start_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    lang = await _get_lang(update)

    await update.effective_message.reply_text(
        msg("welcome", lang),
        parse_mode="Markdown",
        reply_markup=_menu_keyboard(lang),
    )


async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    lang = await _get_lang(update)

    await update.effective_message.reply_text(
        msg("help", lang),
        parse_mode="Markdown",
        reply_markup=_menu_keyboard(lang),
    )


# ---------------------------------------------------------
# Customer account registration
# ---------------------------------------------------------

async def register_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.callback_query:
        await update.callback_query.answer()

    lang = await _get_lang(update)

    await update.effective_message.reply_text(
        msg("register_prompt", lang),
        parse_mode="Markdown",
        reply_markup=_cancel_keyboard(lang),
    )

    return REGISTER_INPUT


async def register_receive(update: Update, context: ContextTypes.DEFAULT_TYPE):
    lang = await _get_lang(update)

    parts = (update.effective_message.text or "").strip().split()

    if len(parts) != 2 or len(parts[1]) != 6 or not parts[1].isdigit():
        await update.effective_message.reply_text(
            msg("register_invalid_format", lang),
            parse_mode="Markdown",
            reply_markup=_cancel_keyboard(lang),
        )
        return REGISTER_INPUT

    customer_code, otp_code = parts
    tg_user = update.effective_user

    try:
        account = await sync_to_async(verify_and_link_telegram)(
            telegram_user_id=tg_user.id,
            telegram_username=tg_user.username or "",
            customer_code=customer_code,
            otp_code=otp_code,
        )

        # Use the saved language preference after linking.
        lang = await _get_lang(update)

        await update.effective_message.reply_text(
            msg(
                "register_success",
                lang,
                name=account.customer.full_name,
                code=account.customer.customer_code,
            ),
            parse_mode="Markdown",
            reply_markup=_menu_keyboard(lang),
        )

        return ConversationHandler.END

    except ValidationError as exc:
        await update.effective_message.reply_text(
            msg(
                "register_error",
                lang,
                error=_validation_error(exc),
            ),
            parse_mode="Markdown",
            reply_markup=_cancel_keyboard(lang),
        )
        return REGISTER_INPUT

    except Exception:
        logger.exception("Unexpected error during Telegram registration")

        await update.effective_message.reply_text(
            msg("error_generic", lang),
            reply_markup=_menu_keyboard(lang),
        )

        return ConversationHandler.END


async def cancel_conv(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.callback_query:
        await update.callback_query.answer()

    lang = await _get_lang(update)

    await update.effective_message.reply_text(
        msg("register_cancelled", lang),
        reply_markup=_menu_keyboard(lang),
    )

    context.user_data.pop("complaint_category", None)

    return ConversationHandler.END


# ---------------------------------------------------------
# Latest water bill
# ---------------------------------------------------------

async def mybill_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    lang = await _get_lang(update)

    customer = await sync_to_async(get_customer_by_telegram_id)(
        update.effective_user.id
    )

    if not customer:
        await update.effective_message.reply_text(
            msg("not_linked", lang),
            parse_mode="Markdown",
            reply_markup=_link_keyboard(lang),
        )
        return

    bill = await sync_to_async(get_latest_bill_for_customer)(customer)

    if not bill:
        await update.effective_message.reply_text(
            msg("no_bill", lang),
            reply_markup=_menu_keyboard(lang),
        )
        return

    text = (
        f"{msg('bill_title', lang)}\n\n"
        f"👤 {msg('bill_customer', lang)}: {customer.full_name}\n"
        f"🆔 {msg('bill_customer_id', lang)}: `{customer.customer_code}`\n"
        f"🔖 {msg('bill_number', lang)}: `{bill.bill_number}`\n"
        f"📅 {msg('bill_period', lang)}: {bill.billing_period.name}\n"
        f"💧 {msg('bill_consumption', lang)}: {bill.consumption} m³\n\n"
        f"💰 {msg('bill_total', lang)}: *{bill.total_amount} ETB*\n"
        f"✅ {msg('bill_paid', lang)}: {bill.amount_paid} ETB\n"
        f"📌 {msg('bill_balance', lang)}: *{bill.outstanding_balance} ETB*\n"
        f"⏰ {msg('bill_due', lang)}: {bill.due_date}\n"
        f"📋 {msg('bill_status', lang)}: *"
        f"{_status_label(bill.status, bill.get_status_display(), lang)}*"
    )

    await update.effective_message.reply_text(
        text,
        parse_mode="Markdown",
        reply_markup=_menu_keyboard(lang),
    )


# ---------------------------------------------------------
# Water usage
# ---------------------------------------------------------

async def usage_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    lang = await _get_lang(update)

    customer = await sync_to_async(get_customer_by_telegram_id)(
        update.effective_user.id
    )

    if not customer:
        await update.effective_message.reply_text(
            msg("not_linked", lang),
            parse_mode="Markdown",
            reply_markup=_link_keyboard(lang),
        )
        return

    readings = await sync_to_async(get_recent_readings_for_customer)(customer)

    if not readings:
        await update.effective_message.reply_text(
            msg("usage_none", lang),
            reply_markup=_menu_keyboard(lang),
        )
        return

    lines = [msg("usage_title", lang)]

    for reading in readings:
        lines.append(
            f"• *{reading.billing_period.name}* · {reading.reading_date}\n"
            f"  {msg('usage_previous', lang)}: {reading.previous_reading}\n"
            f"  {msg('usage_current', lang)}: {reading.current_reading}\n"
            f"  {msg('usage_consumption', lang)}: "
            f"*{reading.consumption} m³*"
        )

    await update.effective_message.reply_text(
        "\n\n".join(lines),
        parse_mode="Markdown",
        reply_markup=_menu_keyboard(lang),
    )


# ---------------------------------------------------------
# Payments
# ---------------------------------------------------------

async def payment_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    lang = await _get_lang(update)

    customer = await sync_to_async(get_customer_by_telegram_id)(
        update.effective_user.id
    )

    if not customer:
        await update.effective_message.reply_text(
            msg("not_linked", lang),
            parse_mode="Markdown",
            reply_markup=_link_keyboard(lang),
        )
        return

    txs = await sync_to_async(get_recent_payments_for_customer)(
        customer, 3
    )

    lines = [
        msg("payment_instructions", lang),
        "\n\n" + msg("payment_title", lang),
    ]

    if not txs:
        lines.append(msg("payment_none", lang))
    else:
        for tx in txs:
            status = _status_label(
                tx.status,
                tx.get_status_display(),
                lang,
            )

            lines.append(
                f"• *{tx.bank_name}*\n"
                f"  {msg('payment_reference', lang)}: "
                f"`{tx.transaction_reference}`\n"
                f"  {msg('payment_amount', lang)}: {tx.amount} ETB\n"
                f"  {msg('payment_status', lang)}: {status}"
            )

    await update.effective_message.reply_text(
        "\n".join(lines),
        parse_mode="Markdown",
        reply_markup=_menu_keyboard(lang),
    )


# ---------------------------------------------------------
# Account history
# ---------------------------------------------------------

async def history_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    lang = await _get_lang(update)

    customer = await sync_to_async(get_customer_by_telegram_id)(
        update.effective_user.id
    )

    if not customer:
        await update.effective_message.reply_text(
            msg("not_linked", lang),
            parse_mode="Markdown",
            reply_markup=_link_keyboard(lang),
        )
        return

    bills = await sync_to_async(list)(
        Bill.objects.filter(customer=customer)
        .exclude(status=Bill.Status.CANCELLED)
        .order_by("-created_at")[:5]
    )

    txs = await sync_to_async(get_recent_payments_for_customer)(
        customer, 5
    )

    lines = [msg("history_title", lang), ""]

    lines.append(msg("history_bills", lang))

    if not bills:
        lines.append(msg("history_no_bills", lang))
    else:
        for bill in bills:
            status = _status_label(
                bill.status,
                bill.get_status_display(),
                lang,
            )

            lines.append(
                f"• `{bill.bill_number}` · {bill.total_amount} ETB\n"
                f"  {msg('bill_paid', lang)}: {bill.amount_paid} ETB\n"
                f"  {msg('bill_status', lang)}: {status}"
            )

    lines.extend(["", msg("history_payments", lang)])

    if not txs:
        lines.append(msg("history_no_payments", lang))
    else:
        for tx in txs:
            status = _status_label(
                tx.status,
                tx.get_status_display(),
                lang,
            )

            lines.append(
                f"• {tx.transaction_date} · {tx.amount} ETB\n"
                f"  {tx.bank_name} · {status}"
            )

    await update.effective_message.reply_text(
        "\n".join(lines),
        parse_mode="Markdown",
        reply_markup=_menu_keyboard(lang),
    )


# ---------------------------------------------------------
# Submit complaints
# ---------------------------------------------------------

async def complaint_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.callback_query:
        await update.callback_query.answer()

    lang = await _get_lang(update)

    customer = await sync_to_async(get_customer_by_telegram_id)(
        update.effective_user.id
    )

    if not customer:
        await update.effective_message.reply_text(
            msg("not_linked", lang),
            parse_mode="Markdown",
            reply_markup=_link_keyboard(lang),
        )
        return ConversationHandler.END

    category_buttons = [
        InlineKeyboardButton(
            f"💧 {_category_label(category, lang)}",
            callback_data=f"complaint_category:{category.value}",
        )
        for category in Complaint.Category
    ]

    rows = [
        category_buttons[index:index + 2]
        for index in range(0, len(category_buttons), 2)
    ]

    rows.append([
        InlineKeyboardButton(
            msg("cancel", lang),
            callback_data="cancel",
        )
    ])

    await update.effective_message.reply_text(
        msg("complaint_title", lang)
        + "\n\n"
        + msg("complaint_choose_category", lang),
        parse_mode="Markdown",
        reply_markup=InlineKeyboardMarkup(rows),
    )

    return COMPLAINT_CATEGORY


async def complaint_category(update: Update, context: ContextTypes.DEFAULT_TYPE):
    lang = await _get_lang(update)

    if update.callback_query:
        await update.callback_query.answer()
        cat = update.callback_query.data.split(":", 1)[1].strip().upper()
    else:
        cat = (update.effective_message.text or "").strip().upper()

    if cat not in Complaint.Category.values:
        await update.effective_message.reply_text(
            msg("complaint_invalid_category", lang),
            reply_markup=_cancel_keyboard(lang),
        )
        return COMPLAINT_CATEGORY

    context.user_data["complaint_category"] = cat

    await update.effective_message.reply_text(
        msg("complaint_description", lang),
        reply_markup=_cancel_keyboard(lang),
    )

    return COMPLAINT_DESC


async def complaint_desc(update: Update, context: ContextTypes.DEFAULT_TYPE):
    lang = await _get_lang(update)

    customer = await sync_to_async(get_customer_by_telegram_id)(
        update.effective_user.id
    )

    if not customer:
        await update.effective_message.reply_text(
            msg("not_linked", lang),
            parse_mode="Markdown",
            reply_markup=_link_keyboard(lang),
        )
        return ConversationHandler.END

    description = (update.effective_message.text or "").strip()

    if not description:
        await update.effective_message.reply_text(
            msg("complaint_empty", lang),
            reply_markup=_cancel_keyboard(lang),
        )
        return COMPLAINT_DESC

    category = context.user_data.get(
        "complaint_category",
        Complaint.Category.OTHER,
    )

    try:
        complaint = await sync_to_async(submit_complaint)(
            customer=customer,
            category=category,
            description=description,
        )

        await update.effective_message.reply_text(
            msg(
                "complaint_submitted",
                lang,
                number=complaint.complaint_number,
                status=_status_label(
                    complaint.status,
                    complaint.get_status_display(),
                    lang,
                ),
            ),
            parse_mode="Markdown",
            reply_markup=_menu_keyboard(lang),
        )

        context.user_data.pop("complaint_category", None)

    except ValidationError as exc:
        await update.effective_message.reply_text(
            msg(
                "register_error",
                lang,
                error=_validation_error(exc),
            ),
            parse_mode="Markdown",
            reply_markup=_cancel_keyboard(lang),
        )
        return COMPLAINT_DESC

    except Exception:
        logger.exception("Unexpected error submitting Telegram complaint")

        await update.effective_message.reply_text(
            msg("error_generic", lang),
            reply_markup=_menu_keyboard(lang),
        )

    return ConversationHandler.END


# ---------------------------------------------------------
# Complaint status
# ---------------------------------------------------------

async def complaints_status_cmd(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):
    lang = await _get_lang(update)

    customer = await sync_to_async(get_customer_by_telegram_id)(
        update.effective_user.id
    )

    if not customer:
        await update.effective_message.reply_text(
            msg("not_linked", lang),
            parse_mode="Markdown",
            reply_markup=_link_keyboard(lang),
        )
        return

    complaints = await sync_to_async(get_recent_complaints_for_customer)(
        customer, 5
    )

    if not complaints:
        await update.effective_message.reply_text(
            msg("complaint_none", lang),
            reply_markup=_menu_keyboard(lang),
        )
        return

    lines = [msg("complaints_title", lang)]

    for complaint in complaints:
        status = _status_label(
            complaint.status,
            complaint.get_status_display(),
            lang,
        )

        category = next(
            (
                _category_label(item, lang)
                for item in Complaint.Category
                if item.value == complaint.category
            ),
            complaint.get_category_display(),
        )

        notes = (
            f"\n  {complaint.resolution_notes}"
            if complaint.resolution_notes
            else ""
        )

        lines.append(
            f"• `{complaint.complaint_number}`\n"
            f"  {msg('complaint_category', lang)}: {category}\n"
            f"  {msg('complaint_status', lang)}: *{status}*"
            f"{notes}"
        )

    await update.effective_message.reply_text(
        "\n\n".join(lines),
        parse_mode="Markdown",
        reply_markup=_menu_keyboard(lang),
    )


# ---------------------------------------------------------
# Language selection
# ---------------------------------------------------------

async def language_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    lang = await _get_lang(update)

    await update.effective_message.reply_text(
        msg("language_title", lang),
        parse_mode="Markdown",
        reply_markup=_language_keyboard(lang),
    )


async def language_callback(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):
    query = update.callback_query
    await query.answer()

    lang = query.data.split(":", 1)[1].strip()

    changed = await sync_to_async(set_customer_language)(
        update.effective_user.id,
        lang,
    )

    if not changed:
        current_lang = await _get_lang(update)

        await update.effective_message.reply_text(
            msg("not_linked", current_lang),
            parse_mode="Markdown",
            reply_markup=_link_keyboard(current_lang),
        )
        return

    await update.effective_message.reply_text(
        msg("language_saved", lang),
        reply_markup=_menu_keyboard(lang),
    )


# ---------------------------------------------------------
# Unknown commands and errors
# ---------------------------------------------------------

async def unknown_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    lang = await _get_lang(update)

    await update.effective_message.reply_text(
        msg("unknown", lang),
        reply_markup=_menu_keyboard(lang),
    )


async def unknown_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    lang = await _get_lang(update)

    await update.effective_message.reply_text(
        msg("unknown", lang),
        reply_markup=_menu_keyboard(lang),
    )


async def error_handler(update: object, context: ContextTypes.DEFAULT_TYPE):
    logger.error(
        "Telegram bot error while handling update",
        exc_info=context.error,
    )

    if isinstance(update, Update) and update.effective_message:
        try:
            lang = await _get_lang(update)

            await update.effective_message.reply_text(
                msg("error_generic", lang),
                reply_markup=_menu_keyboard(lang),
            )
        except Exception:
            logger.exception("Could not send Telegram error message")


# ---------------------------------------------------------
# Inline menu navigation
# ---------------------------------------------------------

async def menu_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    handlers = {
        "mybill": mybill_cmd,
        "usage": usage_cmd,
        "payment": payment_cmd,
        "history": history_cmd,
        "complaints": complaints_status_cmd,
        "language": language_cmd,
        "help": help_cmd,
    }

    handler = handlers.get(query.data)

    if handler:
        await handler(update, context)


# ---------------------------------------------------------
# Telegram command list
# ---------------------------------------------------------

async def _post_init(application: Application):
    await application.bot.set_my_commands([
        BotCommand("start", "Open the main service menu"),
        BotCommand("register", "Link your customer account with OTP"),
        BotCommand("mybill", "View your latest water bill"),
        BotCommand("usage", "View recent water consumption"),
        BotCommand("payment", "Payment status and instructions"),
        BotCommand("history", "Previous bills and payments"),
        BotCommand("complaint", "Submit a new complaint"),
        BotCommand("complaints", "Check complaint status"),
        BotCommand("language", "Switch English / Amharic"),
        BotCommand("help", "Show help information"),
    ])


# ---------------------------------------------------------
# Application setup
# ---------------------------------------------------------

def build_application(token: str) -> Application:
    app = (
        Application.builder()
        .token(token)
        .post_init(_post_init)
        .build()
    )

    register_conv = ConversationHandler(
        entry_points=[
            CommandHandler("register", register_start),
            CallbackQueryHandler(register_start, pattern="^register$"),
        ],
        states={
            REGISTER_INPUT: [
                MessageHandler(
                    filters.TEXT & ~filters.COMMAND,
                    register_receive,
                )
            ],
        },
        fallbacks=[
            CommandHandler("cancel", cancel_conv),
            CallbackQueryHandler(cancel_conv, pattern="^cancel$"),
        ],
    )

    complaint_conv = ConversationHandler(
        entry_points=[
            CommandHandler("complaint", complaint_start),
            CallbackQueryHandler(
                complaint_start,
                pattern="^complaint$",
            ),
        ],
        states={
            COMPLAINT_CATEGORY: [
                MessageHandler(
                    filters.TEXT & ~filters.COMMAND,
                    complaint_category,
                ),
                CallbackQueryHandler(
                    complaint_category,
                    pattern="^complaint_category:",
                ),
            ],
            COMPLAINT_DESC: [
                MessageHandler(
                    filters.TEXT & ~filters.COMMAND,
                    complaint_desc,
                )
            ],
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
            menu_callback,
            pattern="^(mybill|usage|payment|history|complaints|language|help)$",
        )
    )

    app.add_handler(CommandHandler("mybill", mybill_cmd))
    app.add_handler(CommandHandler("usage", usage_cmd))
    app.add_handler(CommandHandler("payment", payment_cmd))
    app.add_handler(CommandHandler("history", history_cmd))
    app.add_handler(CommandHandler("complaints", complaints_status_cmd))
    app.add_handler(CommandHandler("language", language_cmd))

    app.add_handler(
        CallbackQueryHandler(
            language_callback,
            pattern="^lang:(en|am)$",
        )
    )

    app.add_handler(complaint_conv)

    app.add_handler(
        MessageHandler(filters.COMMAND, unknown_cmd)
    )

    app.add_handler(
        MessageHandler(
            filters.TEXT & ~filters.COMMAND,
            unknown_text,
        )
    )

    app.add_error_handler(error_handler)

    return app
