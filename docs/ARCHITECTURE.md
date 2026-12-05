# System Architecture — Ambagiorgis Town Smart Water Billing & Management System

## 1. Architectural Overview

The system is a **modular Django monolith** backed by a centralized **PostgreSQL** database, with **Celery + Redis** for asynchronous and scheduled background tasks.

```
Customers ──► Telegram Bot (python-telegram-bot) ──► Django Service Layer / Internal API ──► PostgreSQL
Water Office Staff ──► Web Dashboard (Django Templates + Bootstrap 5) ──► Django Views & Services ──► PostgreSQL
Bank Statements / Receipts ──► Payment Officer Verification & Reconciliation ──► Django Payments Service ──► PostgreSQL
```

### Key Architectural Principles
1. **Single Source of Truth**: Both the Web Dashboard and Telegram Bot call the same Django service layer (`services.py`) and ORM models. The Telegram bot never accesses PostgreSQL directly.
2. **Service Layer Pattern**: Complex business operations (reading approval, progressive tariff calculation, bill generation, payment verification & atomic allocation, meter replacement) live in dedicated `services.py` modules, wrapped in `django.db.transaction.atomic()`.
3. **Financial Integrity**:
   - All monetary and consumption values use `DecimalField` (never `FloatField`).
   - Historical records (`Customer`, `WaterMeter`, `MeterReading`, `Tariff`, `Bill`, `BankTransaction`, `PaymentAllocation`, `AuditLog`) are protected via `models.PROTECT` and soft-deactivation/status transitions—never hard-deleted.
   - Row-level locking (`select_for_update()`) is used during payment verification and allocation to prevent race conditions and double-spending.
4. **API-Ready Design**: Django REST Framework (DRF) provides structured JSON API endpoints alongside the Django Template views, allowing future mobile apps or decoupled frontends without rewriting business logic.

---

## 2. Django Applications

| App | Responsibility |
| :--- | :--- |
| `accounts` | Custom `User` model (`AUTH_USER_MODEL`), roles, permissions, authentication, OTP/session security, system configuration (`SystemSetting`). |
| `customers` | Customer profiles, categories (`Residential`, `Commercial`, `Institutional`), search/filtering, soft deactivation. |
| `meters` | Water meters, customer assignment, status lifecycle (`Active`, `Inactive`, `Replaced`, `Damaged`), `MeterReplacementHistory`, `MeterReading` submission & approval workflow. |
| `billing` | Configurable `BillingPeriod`, `Tariff`, progressive `TariffSlab`, `Bill`, `BillItem`, bill generation, issuance, adjustments, cancellations. |
| `payments` | `BankTransaction` recording, manual verification/rejection/reversal, atomic `PaymentAllocation` to bills, receipt generation, bank statement reconciliation. |
| `telegram_bot` | `TelegramAccount` linking (OTP-based), `python-telegram-bot` command handlers (`/start`, `/register`, `/mybill`, `/usage`, `/payment`, `/history`, `/complaint`, `/help`), i18n-ready message templates (English + Amharic-ready). |
| `notifications` | `Notification` history, deduplication, delivery tracking, Celery tasks for due-date/overdue reminders and staff announcements. |
| `complaints` | `Complaint` submission (Telegram & Web), categorization, assignment, status tracking, resolution notes. |
| `audit` | Immutable `AuditLog` recording all critical state changes, actor, model, record ID, timestamp, IP, and JSON details. |

---

## 3. Role-Based Access Control (RBAC) Matrix

Permissions are enforced at the **backend** (Django view decorators/mixins, DRF permission classes, and service-layer checks), never solely in templates.

| Capability | Super Admin | Billing Officer | Meter Reader | Payment Officer | Customer (Telegram) |
| :--- | :---: | :---: | :---: | :---: | :---: |
| Manage Staff & Permissions | Yes | No | No | No | No |
| System Settings | Yes | No | No | No | No |
| View Audit Logs | Yes | No | No | No | No |
| Create/Edit Customers | Yes | Yes (view/edit) | View assigned | View only | Own profile only |
| Manage Meters & Replacements | Yes | View | View assigned | View only | Own meters only |
| Submit Meter Readings | Yes | Yes | Yes (assigned) | No | No |
| Approve/Reject Readings | Yes | Yes | Policy-gated (default No) | No | No |
| Manage Tariffs & Slabs | Yes | Policy-gated | No | No | No |
| Generate/Issue/Cancel Bills | Yes | Yes | No | View only | Own bills only |
| Record/Verify/Allocate Payments | Yes | View only | No | Yes | View own status |
| Manage Complaints | Yes | Yes | No | No | Submit & view own |
| Send Announcements | Yes | No | No | No | Receive only |
| View Financial Reports & Exports | Yes | Billing reports | Reading reports | Payment/Recon reports | No |

---

## 4. Core REST API Endpoints (DRF)

All API endpoints require authentication (`SessionAuthentication` or `TokenAuthentication`) and enforce role-based permissions.

- `POST /api/v1/auth/login/` — Staff login
- `GET /api/v1/customers/` — List/search/filter customers
- `POST /api/v1/customers/` — Create customer
- `GET /api/v1/customers/{id}/` — Customer detail
- `GET /api/v1/meters/` — List meters
- `POST /api/v1/meters/{id}/replace/` — Replace meter with history preservation
- `GET /api/v1/readings/` — List meter readings
- `POST /api/v1/readings/` — Submit meter reading
- `POST /api/v1/readings/{id}/approve/` — Approve reading
- `POST /api/v1/readings/{id}/reject/` — Reject reading
- `GET /api/v1/tariffs/` — List tariffs and slabs
- `GET /api/v1/bills/` — List bills
- `POST /api/v1/bills/generate/` — Generate draft bills from approved readings
- `POST /api/v1/bills/{id}/issue/` — Issue draft bill
- `POST /api/v1/bills/{id}/cancel/` — Cancel bill with reason
- `GET /api/v1/payments/` — List bank transactions
- `POST /api/v1/payments/{id}/verify/` — Verify bank transaction
- `POST /api/v1/payments/{id}/allocate/` — Allocate verified payment to bills
- `GET /api/v1/complaints/` — List complaints
- `POST /api/v1/complaints/` — Submit complaint
- `GET /api/v1/audit/` — View audit logs (Super Admin only)
