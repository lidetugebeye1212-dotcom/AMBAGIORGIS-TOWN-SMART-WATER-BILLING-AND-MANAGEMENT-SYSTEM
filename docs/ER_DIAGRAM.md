# Database Design & ER Diagram

## 1. Entity-Relationship Diagram

```mermaid
erDiagram
    User ||--o{ MeterReading : "submits / approves"
    User ||--o{ BankTransaction : "verifies"
    User ||--o{ Complaint : "assigned_to"
    User ||--o{ AuditLog : "performs"
    User ||--o{ Customer : "assigned_meter_reader"

    Customer ||--o{ WaterMeter : "owns"
    Customer ||--o{ Bill : "billed"
    Customer ||--o{ BankTransaction : "pays"
    Customer ||--o| TelegramAccount : "links"
    Customer ||--o{ Notification : "receives"
    Customer ||--o{ Complaint : "submits"

    WaterMeter ||--o{ MeterReading : "records"
    WaterMeter ||--o{ MeterReplacementHistory : "old_meter / new_meter"
    WaterMeter ||--o{ Bill : "for_meter"

    BillingPeriod ||--o{ MeterReading : "period"
    BillingPeriod ||--o{ Bill : "period"

    MeterReading ||--o| Bill : "generates"

    Tariff ||--|{ TariffSlab : "has_slabs"
    Tariff ||--o{ Bill : "applied_tariff"

    Bill ||--|{ BillItem : "line_items"
    Bill ||--o{ PaymentAllocation : "allocated_to"

    BankTransaction ||--o{ PaymentAllocation : "allocates"
```

## 2. Core Entities & Constraints

| Entity | Key Fields | Constraints & Deletion Policy |
| :--- | :--- | :--- |
| `User` | `id`, `username`, `email`, `role`, `phone_number`, `is_active` | Custom `AUTH_USER_MODEL` (`AbstractUser`), role choices (`SUPER_ADMIN`, `BILLING_OFFICER`, `METER_READER`, `PAYMENT_OFFICER`). |
| `Customer` | `id`, `customer_code` (unique), `full_name`, `phone_number`, `address`, `kebele`, `category`, `status`, `assigned_reader` | Indexed on `customer_code`, `phone_number`, `category`, `status`. Soft-deactivated (`INACTIVE`), never hard-deleted. |
| `WaterMeter` | `id`, `meter_number` (unique), `customer` (FK), `installation_date`, `initial_reading`, `status` | `customer` uses `PROTECT`. Status: `ACTIVE`, `INACTIVE`, `REPLACED`, `DAMAGED`. |
| `MeterReplacementHistory` | `id`, `customer`, `old_meter`, `new_meter`, `replacement_date`, `old_meter_final_reading`, `new_meter_initial_reading`, `reason`, `recorded_by` | Preserves full history on meter replacement (`PROTECT`). |
| `BillingPeriod` | `id`, `code` (unique), `name`, `start_date`, `end_date`, `due_date`, `is_closed` | Configurable period (not hardcoded to monthly). `CheckConstraint`: `end_date >= start_date`. |
| `MeterReading` | `id`, `meter`, `billing_period`, `reading_date`, `previous_reading`, `current_reading`, `consumption`, `status`, `is_suspicious`, `submitted_by`, `approved_by`, `photo` | Unique `(meter, billing_period)` for non-rejected readings. `CheckConstraint`: `current_reading >= 0`, `consumption >= 0`. `PROTECT` on `meter` & `billing_period`. |
| `Tariff` | `id`, `name`, `category`, `fixed_charge`, `effective_from`, `effective_to`, `is_active` | `DecimalField(max_digits=12, decimal_places=2)`. Non-overlapping active date ranges per category validated in model/service. |
| `TariffSlab` | `id`, `tariff`, `min_units`, `max_units` (nullable for unbounded top slab), `rate_per_unit`, `order` | Ordered contiguous slabs without gaps/overlaps. |
| `Bill` | `id`, `bill_number` (unique), `customer`, `meter`, `meter_reading` (OneToOne), `billing_period`, `tariff`, `consumption`, `fixed_charge`, `consumption_charge`, `subtotal`, `adjustment_amount`, `total_amount`, `amount_paid`, `outstanding_balance`, `status`, `issue_date`, `due_date` | Unique `(meter, billing_period)` excluding `CANCELLED`. All money fields `DecimalField(12, 2)`. `PROTECT` on all FKs. |
| `BillItem` | `id`, `bill`, `description`, `units`, `unit_rate`, `amount`, `slab` | Captures exact slab breakdown at billing time so tariff edits never alter past bills. |
| `BankTransaction` | `id`, `customer`, `bank_name`, `transaction_reference` (unique), `amount`, `allocated_amount`, `transaction_date`, `status`, `verified_by`, `verified_at`, `reconciled` | Unique `transaction_reference`. `CheckConstraint`: `amount > 0`, `allocated_amount <= amount`. `PROTECT` on `customer`. |
| `PaymentAllocation` | `id`, `transaction`, `bill`, `amount`, `allocated_by`, `allocated_at`, `is_reversed` | `CheckConstraint`: `amount > 0`. Atomic row-locked allocation ensures sum never exceeds transaction amount or bill outstanding balance. |
| `TelegramAccount` | `id`, `customer` (OneToOne), `telegram_user_id` (unique), `telegram_username`, `language`, `is_verified`, `linked_at` | One verified Telegram user per customer account by default. |
| `Notification` | `id`, `customer`, `notification_type`, `title`, `message`, `dedup_key` (unique nullable), `status`, `sent_at`, `error_message` | Prevents duplicate notifications via `dedup_key`. |
| `Complaint` | `id`, `complaint_number` (unique), `customer`, `category`, `description`, `status`, `assigned_to`, `resolution_notes`, `created_at`, `updated_at` | Status lifecycle: `SUBMITTED`, `ASSIGNED`, `IN_PROGRESS`, `RESOLVED`, `REJECTED`. |
| `AuditLog` | `id`, `user`, `action`, `model_name`, `object_id`, `details` (JSONField), `ip_address`, `timestamp` | Append-only; ordinary staff cannot edit or delete. |
