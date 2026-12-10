# telegram_bot/handlers.py
import logging
from asgiref.sync import sync_to_async
from django.core.exceptions import ValidationError
from telegram import BotCommand, InlineKeyboardButton, InlineKeyboardMarkup, Update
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
            [
                InlineKeyboardButton("📋 Complaint status", callback_data="complaints"),
                InlineKeyboardButton("🌐 Language", callback_data="language"),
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


async def _get_lang(update: Update) -> str:
    tg_user = getattr(update, "effective_user", None)
    if not tg_user:
        return "en"
    return await sync_to_async(get_customer_language)(tg_user.id)


async def start_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    lang = await _get_lang(update)
    await update.effective_message.reply_text(
        msg("welcome", lang=lang), parse_mode="Markdown", reply_markup=_menu_keyboard()
    )


async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    lang = await _get_lang(update)
    await update.effective_message.reply_text(
        msg("help", lang=lang), parse_mode="Markdown", reply_markup=_menu_keyboard()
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
            reply_markup=_menu_keyboard(),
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

    readings = await sync_to_async(get_recent_readings_for_customer)(customer)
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

    txs = await sync_to_async(get_recent_payments_for_customer)(customer, 3)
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
    txs = await sync_to_async(get_recent_payments_for_customer)(customer, 5)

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
    if update.callback_query:
        await update.callback_query.answer()
    customer = await sync_to_async(get_customer_by_telegram_id)(update.effective_user.id)
    if not customer:
        await update.effective_message.reply_text(
            msg("not_linked"), parse_mode="Markdown", reply_markup=_link_keyboard()
        )
        return ConversationHandler.END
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
        return COMPLAINT_DESC
    return ConversationHandler.END


async def complaints_status_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    customer = await sync_to_async(get_customer_by_telegram_id)(update.effective_user.id)
    if not customer:
        await update.effective_message.reply_text(
            msg("not_linked"), parse_mode="Markdown", reply_markup=_link_keyboard()
        )
        return

    complaints = await sync_to_async(get_recent_complaints_for_customer)(customer, 5)
    if not complaints:
        await update.effective_message.reply_text(
            "📋 You have not submitted any complaints yet. Use /complaint to report an issue."
        )
        return

    lines = ["📋 *YOUR RECENT COMPLAINTS*"]
    for c in complaints:
        notes = f"\n  Note: {c.resolution_notes}" if c.resolution_notes else ""
        lines.append(
            f"• `{c.complaint_number}` · *{c.get_status_display()}*\n"
            f"  Category: {c.get_category_display()}{notes}"
        )
    await update.effective_message.reply_text("\n\n".join(lines), parse_mode="Markdown")


async def language_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    keyboard = InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton("🇬🇧 English", callback_data="lang:en"),
                InlineKeyboardButton("🇪🇹 አማርኛ (Amharic)", callback_data="lang:am"),
            ]
        ]
    )
    await update.effective_message.reply_text(
        "🌐 *Choose your preferred language:*",
        parse_mode="Markdown",
        reply_markup=keyboard,
    )


async def language_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    lang = query.data.split(":", 1)[1].strip()
    changed = await sync_to_async(set_customer_language)(update.effective_user.id, lang)
    if not changed:
        await update.effective_message.reply_text(
            msg("not_linked"), parse_mode="Markdown", reply_markup=_link_keyboard()
        )
        return
    confirm = "✅ Language updated to English." if lang == "en" else "✅ ቋንቋው ወደ አማርኛ ተቀይሯል።"
    await update.effective_message.reply_text(confirm, reply_markup=_menu_keyboard())


async def unknown_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.effective_message.reply_text(
        "I don’t recognize that command. Type /help to see available services.",
        reply_markup=_menu_keyboard(),
    )


async def unknown_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.effective_message.reply_text(
        "👋 Use the menu below or send /help to view available water-office services.",
        reply_markup=_menu_keyboard(),
    )


async def error_handler(update: object, context: ContextTypes.DEFAULT_TYPE):
    logger.exception("Telegram bot error while handling update", exc_info=context.error)
    if isinstance(update, Update) and update.effective_message:
        try:
            await update.effective_message.reply_text(
                "⚠️ Something went wrong while processing your request. Please try again or type /start."
            )
        except Exception:
            pass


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


async def _post_init(application: Application):
    await application.bot.set_my_commands(
        [
            BotCommand("start", "Open the main service menu"),
            BotCommand("register", "Link your customer account with OTP"),
            BotCommand("mybill", "View your latest water bill"),
            BotCommand("usage", "View recent water consumption"),
            BotCommand("payment", "Payment status & bank instructions"),
            BotCommand("history", "Previous bills & payment history"),
            BotCommand("complaint", "Submit a new complaint"),
            BotCommand("complaints", "Check status of your complaints"),
            BotCommand("language", "Switch language (English / Amharic)"),
            BotCommand("help", "Show help information"),
        ]
    )


def build_application(token: str) -> Application:
    app = Application.builder().token(token).post_init(_post_init).build()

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
    app.add_handler(CallbackQueryHandler(language_callback, pattern="^lang:(en|am)$"))
    app.add_handler(complaint_conv)
    app.add_handler(MessageHandler(filters.COMMAND, unknown_cmd))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, unknown_text))
    app.add_error_handler(error_handler)
    return app
