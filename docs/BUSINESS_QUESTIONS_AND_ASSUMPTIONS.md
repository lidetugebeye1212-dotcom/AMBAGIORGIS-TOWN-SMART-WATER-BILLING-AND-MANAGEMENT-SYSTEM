# Business Questions & Configurable Assumptions

Per Section 23 of the project specification, the following real-world business rules must be confirmed with the **Ambagiorgis Town Water Office**. Until confirmed, the system implements **configurable settings** (`SystemSetting` / `BillingPeriod` / `Tariff` models) rather than hardcoding assumptions.

## 1. Questions for Ambagiorgis Town Water Office

1. **Legacy Software & Migration**: What software (or paper/Excel ledger) is currently used for water billing, and can existing customer/meter records be exported (CSV/Excel)?
2. **Customer Categories**: Are `Residential`, `Commercial`, and `Institutional` the complete list of official categories, or are there additional categories (e.g., Public Tap / Fountain, Industrial)?
3. **Official Tariffs & Slabs**: What are the exact official fixed charges, progressive cubic-meter slabs, and rates (in ETB) for each category?
4. **Meter Reading & Billing Frequency**: Is meter reading monthly, bi-monthly, or on another schedule? What are the exact period cut-off dates?
5. **Due Date & Penalties**: How many days after bill issuance is payment due, and are late-payment penalties or disconnection thresholds applied?
6. **Banks & Integration**: Which Ethiopian banks (e.g., Commercial Bank of Ethiopia, Amhara Bank, Dashen, Awash, Telebirr) are used by customers, and does the office have an authorized bank API or statement-export format (CSV/Excel)?
7. **Partial Payments**: Are partial payments allowed, and in what order should payments be allocated across multiple unpaid bills (e.g., oldest bill first / FIFO)?
8. **Meter Replacements & Resets**: How are meter replacements and reading resets authorized and billed during a mid-period replacement?
9. **Approval Policies**: Can meter readers ever approve their own readings, and can Billing Officers modify tariffs without Super Admin approval?
10. **Telegram Verification Method**: Which OTP/verification method does the office prefer for linking Telegram accounts (e.g., staff-generated linking code at the office, or SMS/phone-number + customer-code OTP)?

## 2. Configurable Defaults Implemented in System

| Policy | Configurable Setting / Mechanism | Safe Default |
| :--- | :--- | :--- |
| Billing Period | `BillingPeriod` model (arbitrary start/end/due dates) | Configurable per period |
| Tariff Rates & Slabs | `Tariff` + `TariffSlab` models | Configurable by Super Admin (no hardcoded official rates) |
| Partial Payments | `SystemSetting.allow_partial_payments` | `True` (configurable) |
| Self-Approval of Readings | `SystemSetting.allow_reader_self_approval` | `False` (strict separation of duties) |
| Billing Officer Tariff Edit | `SystemSetting.billing_officer_manage_tariffs` | `False` (requires explicit authorization) |
| Multiple Customers per Telegram | `SystemSetting.allow_multi_customer_telegram` | `False` (1-to-1 strict isolation) |
| Suspicious Consumption Threshold | `SystemSetting.suspicious_consumption_multiplier` | `3.0x` recent average or configurable cap |
| OTP Expiry | `SystemSetting.otp_expiry_minutes` | `15` minutes |
