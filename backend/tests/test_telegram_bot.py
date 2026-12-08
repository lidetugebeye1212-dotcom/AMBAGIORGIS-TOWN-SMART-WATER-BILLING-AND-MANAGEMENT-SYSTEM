import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from django.core.exceptions import ValidationError
from django.test import SimpleTestCase

from telegram_bot.handlers import (
    COMPLAINT_DESC,
    REGISTER_INPUT,
    complaint_category,
    complaint_desc,
    complaints_status_cmd,
    language_cmd,
    menu_callback,
    mybill_cmd,
    register_start,
    start_cmd,
)


class TelegramBotInterfaceTests(SimpleTestCase):
    def test_start_displays_service_menu(self):
        message = SimpleNamespace(reply_text=AsyncMock())
        update = SimpleNamespace(effective_message=message)

        asyncio.run(start_cmd(update, SimpleNamespace()))

        call = message.reply_text.await_args
        self.assertIn("AMBAGIORGIS WATER", call.args[0])
        self.assertEqual(call.kwargs["parse_mode"], "Markdown")
        callback_data = {
            button.callback_data
            for row in call.kwargs["reply_markup"].inline_keyboard
            for button in row
        }
        self.assertEqual(
            callback_data,
            {
                "mybill",
                "usage",
                "payment",
                "history",
                "register",
                "complaint",
                "complaints",
                "language",
                "help",
            },
        )

    def test_menu_button_acknowledges_and_dispatches_help(self):
        query = SimpleNamespace(data="help", answer=AsyncMock())
        update = SimpleNamespace(callback_query=query)
        context = SimpleNamespace()

        with patch("telegram_bot.handlers.help_cmd", new_callable=AsyncMock) as help_cmd:
            asyncio.run(menu_callback(update, context))

        query.answer.assert_awaited_once()
        help_cmd.assert_awaited_once_with(update, context)

    def test_menu_buttons_dispatch_complaint_status_and_language(self):
        context = SimpleNamespace()
        for callback_data, handler in (
            ("complaints", complaints_status_cmd),
            ("language", language_cmd),
        ):
            with self.subTest(callback_data=callback_data):
                query = SimpleNamespace(
                    data=callback_data,
                    answer=AsyncMock(),
                )
                update = SimpleNamespace(callback_query=query)

                with patch(
                    f"telegram_bot.handlers.{handler.__name__}",
                    new_callable=AsyncMock,
                ) as callback_handler:
                    asyncio.run(menu_callback(update, context))

                query.answer.assert_awaited_once()
                callback_handler.assert_awaited_once_with(update, context)

    def test_registration_button_starts_linking_flow(self):
        query = SimpleNamespace(answer=AsyncMock())
        message = SimpleNamespace(reply_text=AsyncMock())
        update = SimpleNamespace(callback_query=query, effective_message=message)

        state = asyncio.run(register_start(update, SimpleNamespace()))

        query.answer.assert_awaited_once()
        self.assertEqual(state, REGISTER_INPUT)
        self.assertIn("Secure account linking", message.reply_text.await_args.args[0])

    def test_unlinked_customer_gets_single_link_action_not_full_menu(self):
        message = SimpleNamespace(reply_text=AsyncMock())
        update = SimpleNamespace(
            effective_user=SimpleNamespace(id=42),
            effective_message=message,
        )

        with patch("telegram_bot.handlers.get_customer_by_telegram_id", return_value=None):
            asyncio.run(mybill_cmd(update, SimpleNamespace()))

        markup = message.reply_text.await_args.kwargs["reply_markup"]
        callbacks = [
            button.callback_data
            for row in markup.inline_keyboard
            for button in row
        ]
        self.assertEqual(callbacks, ["register"])

    def test_complaint_category_button_advances_to_description(self):
        query = SimpleNamespace(
            data="complaint_category:LEAKAGE",
            answer=AsyncMock(),
        )
        message = SimpleNamespace(reply_text=AsyncMock())
        update = SimpleNamespace(callback_query=query, effective_message=message)
        context = SimpleNamespace(user_data={})

        state = asyncio.run(complaint_category(update, context))

        query.answer.assert_awaited_once()
        self.assertEqual(state, COMPLAINT_DESC)
        self.assertEqual(context.user_data["complaint_category"], "LEAKAGE")

    def test_complaint_submission_validation_keeps_description_step_open(self):
        message = SimpleNamespace(text=" ", reply_text=AsyncMock())
        update = SimpleNamespace(
            effective_user=SimpleNamespace(id=42),
            effective_message=message,
        )
        context = SimpleNamespace(user_data={"complaint_category": "LEAKAGE"})
        customer = SimpleNamespace()

        with (
            patch(
                "telegram_bot.handlers.get_customer_by_telegram_id",
                return_value=customer,
            ),
            patch(
                "telegram_bot.handlers.submit_complaint",
                side_effect=ValidationError("Invalid input"),
            ),
        ):
            state = asyncio.run(complaint_desc(update, context))

        self.assertEqual(state, COMPLAINT_DESC)
