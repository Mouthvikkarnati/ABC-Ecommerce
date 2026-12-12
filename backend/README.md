# ABC Online Shopping API

FastAPI shopping API with a checkout API on port 8000 and a payment simulator on port 9000. Checkout data and successful simulator results are persisted in the same PostgreSQL database.

## Requirements

- Python 3.12 (project target)
- PostgreSQL (local instance)

## Setup (PowerShell)

Run from the workspace root. The shared virtual environment stays at the root;
backend commands run from the `backend` directory:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
Set-Location .\backend
pip install -r requirements.txt
Copy-Item .env.example .env
```

Edit `.env`. Set a private JWT signing key and PostgreSQL database connection details:

```env
# PostgreSQL example (replace with your database credentials)
DATABASE_URL=postgresql+psycopg://postgres:password@localhost:5432/ecommerce
ASYNC_DATABASE_URL=postgresql+asyncpg://postgres:password@localhost:5432/ecommerce

JWT_SECRET_KEY=replace-with-a-long-random-secret
JWT_ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30
REFRESH_TOKEN_EXPIRE_DAYS=14
REFRESH_COOKIE_SECURE=false
PAYMENT_API_KEY=replace-with-a-second-long-random-secret
GATEWAY_BASE_URL=http://127.0.0.1:9000
```

For a local signing key, generate a random value with:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Apply database migrations:

```powershell
python -m alembic upgrade heads
```

## Run

Start the services in two PowerShell terminals from the backend directory.
Activate the shared environment in each terminal with
`..\.venv\Scripts\Activate.ps1`:

```powershell
# Terminal 1: checkout API
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload

```

```powershell
# Terminal 2: payment verification API
python -m uvicorn payment_simulator.main:app --host 127.0.0.1 --port 9000 --reload
```

The servers stay running in their terminals. Stop them with `Ctrl+C`.

- Checkout API docs: http://127.0.0.1:8000/docs
- Payment simulator docs: http://127.0.0.1:9000/docs
- Health checks: `/health` on both ports

The catalog must contain an active product before you can add an item to a cart and check out.

Product images are optional. Admin product create/update requests can include an
`image_url` with an HTTP or HTTPS image address; public product responses return
that field. Apply database migrations with `python -m alembic upgrade heads`.

## Delivery, cancellation, and payment methods

- The migration merges the two previous Alembic heads. Back up your database
  before running `python -m alembic upgrade heads`. Existing orders are marked
  `UNKNOWN`: their delivery status and date cannot be inferred. New orders start
  at `PENDING`; agents can mark eligible orders `OUT_FOR_DELIVERY`, then
  `DELIVERED`. Delivery agents can view all orders, not just assigned orders.
  Dates used in the delivery filter are UTC.
- `CANCELLABLE_DELIVERY_STATUSES` defaults to `PENDING,CONFIRMED,PROCESSING`.
  It may be narrowed to any subset of these values, including an empty value to
  disable cancellation. `RETURN_WINDOW_DAYS` defaults to `7`: requests are
  accepted through the seventh UTC calendar day after delivery. Restart the
  API after changing either setting. Customers can cancel only their own
  eligible orders; cancellation is immediate and stock is restored once.
  Cancelled orders show delivery status `CANCELLED` in customer and staff views,
  including older cancellations; delivery filters use this same status.
  Managers can approve or reject the cancellation review for audit purposes;
  neither decision reverses the already-completed cancellation.
  One return per delivered order may be requested; a manager reviews it.
  The customer's order page shows **Request return** only after delivery with a
  recorded delivery date, within the configured return window, and before any
  return request. Cancelled orders cannot be returned.
- Managers review returns and refund decisions and must enter a reason. Refund
  approval records `MANUAL_PENDING`, not a completed payment. A manager may mark
  it `COMPLETED` only after confirming the manual refund. No automated refund
  provider is integrated; cancelled COD orders may require no refund if cash
  was never collected. Decide this during review. COD payment remains pending:
  the application does not currently record cash collection.
- COD requires a delivery address and uses a retry-safe checkout key. An unpaid
  card or UPI checkout can be replaced by COD; a payment already being processed
  must be resolved using its original verification ID first. Card and UPI are
  simulated test payments only: use a
  fictional UPI ID such as `test@bank`, never real payment details. The simulator
  does not send money or confirm a real UPI payment. A real UPI-capable gateway,
  credentials, payment initiation and authenticated confirmation integration
  are required for real payments.
- Register staff accounts normally; registration always creates a `customer`.
  A Super Admin can then assign `support`, `admin`, `manager`, or `delivery_agent`,
  or change staff back to `customer`. Role changes invalidate the affected user's
  existing sessions; log in again to use the new dashboard.

## Super Admin

Super Admin (`super_admin`) has access to the Admin, Manager, and Delivery
dashboards and is the only application role allowed to list users and change
their roles. Its home screen is `/super_admin`, with persistent navigation to
all three workspaces. Ordinary Admin and Support access does not include user
administration.

To bootstrap the first Super Admin, register a new account normally and verify
its email. Then run the following in PostgreSQL, replacing the email address:

```sql
BEGIN;
UPDATE public.users
SET role = 'super_admin', auth_version = auth_version + 1
WHERE lower(email) = lower('your-registered-email@example.com')
  AND is_active = TRUE
  AND email_verified = TRUE
RETURNING user_id, email, role;
COMMIT;
```

Confirm exactly the intended account is returned. Zero rows means the address
does not match an active, verified account. Log out and log in again afterward.
This bootstrap is manual: no account is promoted automatically and no database
migration is needed because roles already use a text column.

- `GET /api/super-admin/users?search=&offset=0&limit=20` lists users, with
  name/email search and pagination (maximum page size 100). Responses exclude
  password hashes and authentication versions.
- `PATCH /api/super-admin/users/{user_id}/role` accepts
  `{"role":"customer"}` or `support`, `admin`, `manager`, `delivery_agent`.
  The UI/API cannot grant `super_admin`; additional Super Admins require the
  same deliberate PostgreSQL procedure.
- Role changes are serialized with row locks, logged with actor/target IDs and
  old/new roles, and increment the target's `auth_version`. A no-op role save
  does not revoke sessions. Verification and active status are not changed.
- The last active, email-verified Super Admin cannot be demoted through the
  application. If another usable Super Admin exists, self-demotion is allowed
  and immediately signs that user out. Direct database changes bypass these
  application guards; do not remove your final usable Super Admin manually.

## Payment Flow

Login returns HTTP 401 with `message: "Invalid email or password."` for either
an unknown email or an incorrect password. Registration does not create an account until its emailed code is verified.
A correct password for an unverified account created before this change returns
HTTP 403 with instructions to verify email.

1. Configure SMTP as described below. Register at port 8000, verify the emailed
   code, then log in and authorize Swagger with the returned bearer token.
2. Add a catalog product to the cart using `POST /api/cart/items`:

```json
{"items": [{"product_id": 1, "quantity": 1}]}
```

3. Create a checkout using `POST /api/orders/checkout`, choosing `Card` or `UPI`:

```json
{"payment_method": "Card"}
```

The response contains `checkout_id`, a five-digit `verification_id`, `payment_method`, and the authoritative `total_amount`. Checkout does not call the simulator or collect payment details.

4. Request an email code at port 8000 using `POST /api/payments/otp/request`
   with the verification ID and card/billing details:

```json
{
    "verification_id": "12345",
    "payment_method": "Card",
    "card": {
        "card_number": "4111111111111111",
        "expiry_month": 12,
        "expiry_year": 2030,
        "cvv": "123",
        "cardholder_name": "Test Customer"
    },
    "billing_address": {
        "name": "Test Customer",
        "line1": "123 Example Street",
        "city": "Springfield",
        "postal_code": "12345",
        "country": "US"
    }
}
```

For simulated UPI, prepare the checkout with `{"payment_method": "UPI"}`
and submit instead:

```json
{
    "verification_id": "12345",
    "payment_method": "UPI",
    "upi_id": "test@bank",
    "billing_address": {
        "name": "Test Customer",
        "line1": "123 Example Street",
        "city": "Springfield",
        "postal_code": "12345",
        "country": "US"
    }
}
```

5. Submit the same details to `POST /api/payments/process`, adding
   `"otp_challenge_id": "<challenge_id from step 4>"` and
   `"otp_code": "<six-digit emailed code>"`. The email includes the authoritative
   total. Changing payment details, billing address, checkout, or total requires
   a new code. Missing/invalid/expired OTPs cannot reserve stock or initiate payment.

Replace `12345` with the checkout's verification ID. The method must match the
checkout, especially when retrying an uncertain payment. Use fictional test
data only. Port 8000 calls the API-key-protected simulator after verification;
UPI IDs are not stored in the payment verification record. Payment details and
codes are kept only in React memory, not browser storage or OTP database rows.
Already-pending/finalizing and completed retries do not require a second OTP;
a declined payment returns to awaiting-payment and requires a fresh code.
COD does not require payment OTP.

The checkout OTP is **payment authorization**, separate from registration email
verification. It confirms authorization through the customer's account email;
it does not establish card or bank-account ownership. Bank-issued cardholder
authentication (such as 3-D Secure) requires integration with a real payment gateway.

On success, the response includes order ID, transaction ID, UTR, last four digits, amount, and timestamp. Stock is reserved before charging; a decline releases it and creates no order. A confirmed success commits the order, payment, checkout state, and cart update together, then schedules the order-confirmation background task. On timeout, retry with the same verification ID; the simulator uses it as the idempotency key.

An empty cart returns `400`. Repeated successful requests return the existing order and do not charge or notify twice.

## Real email setup and account verification

1. Back up PostgreSQL, stop application writes, and apply
   `python -m alembic upgrade heads` before restarting the API. Revision
   `d845ca043003` adds email challenges, persistent limits, the email outbox, and
   user verification/session-version columns. Existing accounts are grandfathered
   as verified; only new registrations require verification. Do not copy the
   example over an existing `.env` containing local database credentials.
2. Add the SMTP and OTP settings from `.env.example` to your backend `.env`.
   Credentials must remain outside source control and frontend `VITE_*` settings.
   Use authenticated SMTP with `SMTP_SECURITY=starttls`/port `587`, or `ssl`/port
   `465`, as required by your provider. Certificate verification is always enabled.
   Set `SMTP_HOST`, `SMTP_USERNAME`, `SMTP_PASSWORD`, and `SMTP_FROM_EMAIL`;
   the sender must be authorized by the provider. For Gmail, enable two-step
   verification and use an app password where the account permits it, not the
   normal sign-in password. Other providers may require a verified sender/domain
   and SPF/DKIM setup.
3. Generate a separate OTP secret with
   `python -c "import secrets; print(secrets.token_urlsafe(48))"` and put the value
   in `OTP_SECRET_KEY` (at least 32 characters). Do not reuse the JWT or gateway
   key. Restart after changing settings. Rotating this key invalidates outstanding
   codes/reset sessions and resets the hashed rate-limit scopes.
4. Use an inbox you control for customer accounts. Placeholder addresses such as
   `customer@test.com` are not usable test inboxes. First exercise registration
   verification and recovery with a real controlled address; inspect provider
   delivery/bounce reporting and spam folders. Automated tests mock delivery and
   do not prove external inbox delivery.

There is no pretend-send fallback: missing/invalid configuration returns HTTP
503 for registration and OTP requests. Payment OTP returns success only after
the SMTP server accepts the message; SMTP acceptance is not an inbox-delivery
guarantee. Public registration/recovery requests deliberately return a generic
HTTP 202 receipt for eligible, unknown, inactive, or already-verified accounts.
Sending occurs after that response to avoid exposing account existence through
provider failures/timing. A failed send is logged without its content and cannot
be verified; use resend after the cooldown. The UI never claims these public
messages were sent. If the API stops before a public background send, request
another code; plaintext OTPs are not persisted for automatic retries.

- New registration returns an OTP receipt, **not** a user record (HTTP 202,
  replacing the previous 201 contract). Verify with
  `POST /api/auth/email-verification/verify` using `challenge_id` and `code`.
  Resend via `POST /api/auth/email-verification/request` with `email`.
- Forgot password: request with `POST /api/auth/password-reset/request` and
  `{"email":"..."}`; verify with `POST /api/auth/password-reset/verify` and
  `{"challenge_id":"...","code":"123456"}`. Use the returned opaque `reset_token`
  with `challenge_id`, `new_password`, and `confirm_password` at
  `POST /api/auth/password-reset/complete`. Passwords must match and satisfy
  registration strength rules. The reset token expires after 10 minutes, is
  one-use, and stays only in page memory. Successful reset invalidates existing
  JWTs and all outstanding account OTPs; log in again.
- Codes are six digits and stored only as keyed hashes. Defaults: 10-minute
  expiry, 60-second resend cooldown, 5 sends and 5 verification attempts per
  purpose/email per hour. Resending replaces the previous code **without**
  resetting attempts. IP budgets default to 20 sends and 60 verifications per
  purpose/hour; payment verification also has a per-user budget. Persistent
  limits survive restarts. The `.env.example` lists supported bounds/settings.
- Protect real deployments with HTTPS, a protected database, and appropriate
  trusted reverse-proxy/IP handling. Keep the simulator internal: these changes
  add real email, **not real Card/UPI payments or automatic bank refunds**.

### Customer order messages and retries

Only allowlisted order **placed**, **cancelled**, and **refund completed** events
queue emails to the customer. Refund approval/review is not a completed refund
and sends no refund-completed email. No logs, debug messages, OTPs, card details,
or internal events are included in order messages.

The outbox record commits with the order change. SMTP failures do not undo
successful orders, cancellations, or refunds. After each order action a background
task dispatches up to 20 due messages; one record per order/event prevents duplicate
queueing. Inspect `customer_emails.status`, `attempts`, `available_at`, and
`last_error` for delivery state; errors store only the exception class.

Run this from the backend directory to dispatch/retry due messages:

```powershell
..\.venv\Scripts\python.exe -m app.services.notifications_service
```

**For unattended retries, schedule that command every minute** (for example with
Windows Task Scheduler), setting its working directory to the backend directory.
There is no always-on retry worker built into the API. Failures back off by
1, 2, 4, then 8 minutes, up to 5 attempts. After correcting the provider problem,
an administrator can explicitly requeue an exhausted message by its specific ID:

```sql
UPDATE customer_emails
SET status = 'QUEUED', attempts = 0, available_at = CURRENT_TIMESTAMP, last_error = NULL
WHERE id = <reviewed_email_id> AND status = 'FAILED';
```

Delivery is at-least-once: a process crash after SMTP acceptance but before marking
the row sent may produce a duplicate email on retry. It never repeats a payment.

## API Endpoints

Port 8000:

- `POST /api/auth/register`
- `POST /api/auth/login`
- `POST /api/auth/email-verification/request`
- `POST /api/auth/email-verification/verify`
- `POST /api/auth/password-reset/request`
- `POST /api/auth/password-reset/verify`
- `POST /api/auth/password-reset/complete`
- `GET /api/products`
- `POST /api/cart/items`
- `GET /api/cart`
- `POST /api/orders/checkout`
- `POST /api/payments/otp/request`
- `POST /api/payments/process`
- `POST /api/payments/execute`
- `GET /api/orders/{user_id}/{order_id}`
- `GET /api/orders/me`

Port 9000:

- `POST /api/payments/charge` (internal; requires `X-API-Key` and `Idempotency-Key`)
- `GET /health`

`/api/payments/execute` and `/api/payments/authorize` are hidden compatibility aliases for `/api/payments/process`.

## Tests

Run the automated suite from the backend directory with the shared virtual
environment activated:

```powershell
python -m pytest -q
```

Run static lint checks with:

```powershell
python -m ruff check --select E9,F63,F7,F82 app tests migrations
```

Work on a feature branch, run the checks above, and open a pull request to `main`. GitHub Actions runs the same lint and test checks on pushes to `main` and pull requests targeting `main`; resolve conflicts and rerun checks before merging.

Tests are in `tests/`. They use a separate SQLite test database; application data is not used. To view coverage for authentication, authorization, admin, checkout, payment, integration, and async service code (after installing requirements):

```powershell
python -m pytest --cov=app.services.auth_service --cov=app.dependencies.auth --cov=app.dependencies.authorization --cov=app.routers.admin_router --cov=app.services.admin_services --cov=app.services.order_service --cov=app.routers.payment_router --cov=app.integrations.payment_client --cov=app.services.payment_service --cov=payment_simulator.main --cov=app.services.async_order_service --cov-report=term-missing
```

## Async and Logging Notes

`GET /api/orders/me` uses an asynchronous SQLAlchemy session and repository. Payment processing uses asynchronous HTTPX with bounded retries, an idempotency key, and a process-local circuit breaker. Checkout and order writes use synchronous SQLAlchemy transactions. Request logs are JSON and carry an `X-Request-ID`; payment/order audit events exclude bearer tokens, card numbers, and CVVs.

## Troubleshooting

- If a port is already in use, use `Get-NetTCPConnection -LocalPort 8000` or `Get-NetTCPConnection -LocalPort 9000` to identify its owning process. Stop only the process you intend to replace.
- Run `python -m alembic upgrade heads` before starting the services. Both services must use the same `DATABASE_URL`.
- Keep `.env` and credentials local. `.env.example` contains placeholders and is safe to share.

