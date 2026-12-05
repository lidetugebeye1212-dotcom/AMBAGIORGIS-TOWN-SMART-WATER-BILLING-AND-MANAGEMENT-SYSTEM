# Ambagiorgis Town Smart Water Billing and Management System

A production-oriented, modular Django + PostgreSQL + Bootstrap 5 + Telegram Bot system for **Ambagiorgis Town Water Office, Ethiopia**.

## Features Implemented
- **Custom User & RBAC (`accounts`)**: Super Administrator, Billing Officer, Meter Reader, Payment Officer; backend-enforced permissions; configurable `SystemSetting` policies.
- **Customer Management (`customers`)**: Auto-generated `ATW-XXXXX` codes, categories (Residential, Commercial, Institutional), search/filter, soft deactivation preserving historical records.
- **Water Meter & Reading Management (`meters`)**: Meter registration, replacement with full `MeterReplacementHistory` preservation, reading submission, negative/lower-reading validation, duplicate prevention, suspicious consumption flagging, separation-of-duties approval workflow.
- **Configurable Tariffs & Billing (`billing`)**: Arbitrary `BillingPeriod` schedules, progressive `TariffSlab` calculations using `Decimal`, bill generation from approved readings, immutable `BillItem` snapshots, issuance, adjustments, and cancellations.
- **Bank Payment Management & Reconciliation (`payments`)**: Manual bank transaction recording, duplicate reference prevention, staff verification/rejection, atomic row-locked `PaymentAllocation` (supporting partial payments and multi-transaction bill settlement), receipts, reversals, and statement reconciliation.
- **Web Administration Dashboard (`templates/`, `config/`)**: Responsive Bootstrap 5 UI, KPI overview, CRUD & workflow pages, financial/operational reports with CSV & PDF exports.
- **Telegram Customer Bot (`telegram_bot`)**: `python-telegram-bot` integration with OTP-based account linking (`/register`), `/start`, `/mybill`, `/usage`, `/payment`, `/history`, `/complaint`, `/help`, strict customer data isolation, and English + Amharic-ready i18n catalog.
- **Notifications & Complaints (`notifications`, `complaints`)**: Deduplicated Telegram notifications, Celery scheduled reminders, staff announcements, and full complaint lifecycle.
- **Audit Logging (`audit`)**: Append-only, read-only `AuditLog` for all sensitive actions.
- **Deployment (`Dockerfile`, `docker-compose.yml`, `deploy/`)**: PostgreSQL, Redis, Gunicorn, Celery worker/beat, Telegram bot service, Nginx reverse proxy, and `pg_dump` backup script.

## Quick Local Setup (Development)
1. Copy `.env.example` to `.env` (or set `USE_SQLITE_FOR_DEV=True` for quick local testing without PostgreSQL).
2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
3. Run migrations and seed **fictional** sample data:
   ```bash
   python manage.py migrate
   python manage.py seed_sample_data
   ```
4. Run automated tests:
   ```bash
   python manage.py test tests
   ```
5. Start the web server:
   ```bash
   python manage.py runserver
   ```
6. Start the Telegram bot (requires `TELEGRAM_BOT_TOKEN` in `.env`):
   ```bash
   python manage.py run_telegram_bot
   ```

## Remaining Limitations & Pending Office Confirmations
- Official Ambagiorgis Town tariff rates, billing period schedule, penalty rules, and bank statement import formats must be confirmed with the Water Office (see [docs/BUSINESS_QUESTIONS_AND_ASSUMPTIONS.md](docs/BUSINESS_QUESTIONS_AND_ASSUMPTIONS.md)).
- No live bank API is integrated (per security rules, no fake bank APIs were invented; manual verification and reconciliation are implemented).
- Amharic translations in `telegram_bot/i18n.py` are provided as an initial structure and should be reviewed by native staff before production rollout.

## Documentation
- [System Architecture](docs/ARCHITECTURE.md)
- [Database ER Diagram](docs/ER_DIAGRAM.md)
- [Business Questions & Assumptions](docs/BUSINESS_QUESTIONS_AND_ASSUMPTIONS.md)
- [REST API Reference](docs/API.md)
- [Deployment Guide](docs/DEPLOYMENT.md)
