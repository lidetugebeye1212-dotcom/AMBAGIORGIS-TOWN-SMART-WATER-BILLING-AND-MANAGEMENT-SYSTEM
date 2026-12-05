from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from telegram_bot.handlers import build_application


class Command(BaseCommand):
    help = "Run the Ambagiorgis Town Water Office Telegram Bot (long-polling)."

    def handle(self, *args, **options):
        token = getattr(settings, "TELEGRAM_BOT_TOKEN", "")
        if not token or token == "change-me-telegram-bot-token":
            raise CommandError("TELEGRAM_BOT_TOKEN is not configured in environment variables.")
        self.stdout.write(self.style.SUCCESS("Starting Ambagiorgis Water Telegram Bot..."))
        app = build_application(token)
        app.run_polling()
