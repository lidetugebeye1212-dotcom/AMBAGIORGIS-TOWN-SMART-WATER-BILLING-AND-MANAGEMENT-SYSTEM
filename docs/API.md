# REST API Documentation (`/api/v1/`)

All endpoints require authentication (`SessionAuthentication` or `TokenAuthentication`) and enforce backend RBAC permissions.

| Endpoint | Methods | Allowed Roles | Description |
| :--- | :--- | :--- | :--- |
| `/api/v1/customers/` | `GET, POST` | Admin, Billing, Reader (own), Payment (view) | List/create customers |
| `/api/v1/customers/{id}/` | `GET, PUT, PATCH` | Admin, Billing | Customer details |
| `/api/v1/meters/` | `GET, POST` | Admin, Billing, Reader | List/register water meters |
| `/api/v1/readings/` | `GET` | Admin, Billing, Reader | List meter readings |
| `/api/v1/readings/{id}/approve/` | `POST` | Admin, Billing | Approve pending reading |
| `/api/v1/tariffs/` | `GET` | Admin, Billing | List configured tariffs |
| `/api/v1/bills/` | `GET` | Admin, Billing, Payment | List bills |
| `/api/v1/bills/{id}/issue/` | `POST` | Admin, Billing | Issue draft bill |
| `/api/v1/payments/` | `GET` | Admin, Payment, Billing | List bank transactions |
| `/api/v1/payments/{id}/verify/` | `POST` | Admin, Payment | Verify bank transaction |
| `/api/v1/complaints/` | `GET` | Admin, Billing | List customer complaints |
| `/api/v1/audit/` | `GET` | Super Admin only | Read-only audit log |
