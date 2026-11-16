# ABC Online Shopping API

FastAPI shopping API with a checkout API on port 8000 and a payment simulator on port 9000. Checkout data and successful simulator results are persisted in the same database.

## Requirements

- Python 3.12 (project target)
- PostgreSQL, or SQLite for local development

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

Edit `.env`. Set a private JWT signing key and the database URL. `DATABASE_URL` must be the same for both services. The default SQLite URL stores `shopping.db` in the backend directory.

```env
DATABASE_URL=sqlite:///./shopping.db
JWT_SECRET_KEY=replace-with-a-long-random-secret
JWT_ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30
PAYMENT_API_KEY=replace-with-a-second-long-random-secret
GATEWAY_BASE_URL=http://127.0.0.1:9000
```

For a local signing key, generate a random value with:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Apply database migrations:

```powershell
python -m alembic upgrade head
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
that field. Apply database migrations with `python -m alembic upgrade head`.

## Payment Flow

Login returns HTTP 401 with `message: "Wrong password."` for an existing account
with an incorrect password, or `message: "User does not exist. Please register."`
for an unknown email. These distinct messages reveal whether an email is registered.
The login screen uses a generic request-failed message for other login failures.

1. Register and log in at port 8000, then authorize the checkout Swagger page with the returned bearer token.
2. Add a catalog product to the cart using `POST /api/cart/items`:

```json
{"items": [{"product_id": 1, "quantity": 1}]}
```

3. Create a checkout using `POST /api/orders/checkout`:

```json
{"payment_method": "Card"}
```

The response contains `checkout_id`, a five-digit `verification_id`, and the authoritative `total_amount`. Checkout does not call the simulator or collect card details.

4. Submit payment at port 8000 using `POST /api/payments/process` with the verification ID and card/billing details:

```json
{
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

Use test card data only, never real card details. Port 8000 calls the API-key-protected simulator only after this request. The card number and CVV are not persisted or logged; the database stores only the last four digits and successful transaction result.

On success, the response includes order ID, transaction ID, UTR, last four digits, amount, and timestamp. Stock is reserved before charging; a decline releases it and creates no order. A confirmed success commits the order, payment, checkout state, and cart update together, then schedules the order-confirmation background task. On timeout, retry with the same verification ID; the simulator uses it as the idempotency key.

An empty cart returns `400`. Repeated successful requests return the existing order and do not charge or notify twice.

## API Endpoints

Port 8000:

- `POST /api/auth/register`
- `POST /api/auth/login`
- `GET /api/products`
- `POST /api/cart/items`
- `GET /api/cart`
- `POST /api/orders/checkout`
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
- Run `python -m alembic upgrade head` before starting the services. Both services must use the same `DATABASE_URL` and run from the backend directory when using relative SQLite paths.
- Keep `.env`, `token.txt`, and database files local. `.env.example` contains placeholders and is safe to share.

