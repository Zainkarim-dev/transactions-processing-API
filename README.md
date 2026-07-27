# Transactions Processing API

Ever wonder what's actually happening behind a bank app when you send money, put a hold on a purchase, or check your balance? This is that system, built from scratch: a production-style FastAPI backend that handles users, accounts, transactions, and holds the way a real financial platform would.

Concretely: every transfer is checked against **available balance** (ledger balance minus anything currently on hold), deposits and transfers require an `Idempotency-Key` so retried requests can't double-post, and authorization holds use row-level locking (`SELECT ... FOR UPDATE`) so two concurrent requests against the same account can't race each other. No toy endpoints or placeholder responses — every route returns real, structured data, and the whole stack runs locally or in Docker with one command.

[![FastAPI](https://img.shields.io/badge/FastAPI-0.95%2B-009688?logo=fastapi)](https://fastapi.tiangolo.com/)
[![Python](https://img.shields.io/badge/Python-3.11-blue?logo=python)](https://www.python.org/)
[![License](https://img.shields.io/badge/license-MIT-lightgrey)](#license)

## Overview

- **FastAPI** — async Python web framework
- **PostgreSQL** (via SQLAlchemy 2.0 + `asyncpg`) — persistence
- **Redis** — caching and rate limiting
- **JWT** (`python-jose`) + **Argon2** (`passlib`) — authentication and password hashing
- **Swagger / ReDoc** — interactive API docs at `/docs` and `/redoc`
- **Docker Compose** — one-command local stack (API, Postgres, Redis, Nginx)

## Tech Stack

| Layer | Tool |
|---|---|
| Web framework | FastAPI, Uvicorn |
| Database | PostgreSQL, SQLAlchemy (async), asyncpg |
| Caching / rate limiting | Redis |
| Auth | JWT (python-jose), Argon2 password hashing (passlib) |
| Config | pydantic-settings |
| Testing | pytest, httpx |
| Reverse proxy | Nginx |
| Containerization | Docker, Docker Compose |

## Key Engineering Features

- **Available-balance accounting.** Each account tracks a `balance` and a `pending_hold_amount`. Spendable funds are always `balance - pending_hold_amount`, so an authorization hold can reserve money without touching the ledger balance until it's captured or released.
- **Idempotent writes.** `POST /deposit` and `POST /transfer` require an `Idempotency-Key` header. Hold creation goes further: it looks up any existing hold with the same key *before* creating a new one, so a retried request can't create a duplicate hold.
- **Row-level locking on holds.** Creating, capturing, and releasing a hold each run inside an explicit `db.begin()` transaction using `SELECT ... FOR UPDATE` on the account and hold rows — preventing two concurrent requests from double-spending the same funds.
- **Ledger entries on capture.** Capturing a hold writes both a `Transactions` row and a `LedgerEntry` row, then debits the account balance and closes the hold — keeping an auditable trail of *why* a balance changed, not just what it changed to.
- **Guarded account/user lifecycle.** Accounts can't be closed or deleted unless their balance is zero (deletion also requires no pending holds), and a user can't be deleted while they still have open accounts.
- **Currency-safe transfers.** Transfers validate that the sender, receiver, and request payload all share the same currency before any funds move.

## Architecture

```
Client
  │
  ▼
Nginx (reverse proxy, :80)
  │
  ▼
FastAPI app (Uvicorn, :8000)
  ├── routers: auth · users · accounts · transactions (deposit/transfer/lookup) · holds
  ├── services: AuthService · UserService · AccountService · Hold_service
  └── SQLAlchemy (async) ORM
        │
        ▼
   PostgreSQL (accounts, users, transactions, holds, ledger entries)

Redis ── caching + rate limiting, used alongside the request path above
```

## How a Transfer Works

`POST /transfer` (in `app/api/endpoints/transactions_v2.py`):

1. Client sends sender/receiver account IDs, amount, and currency, with an `Idempotency-Key` header
2. Sender and receiver accounts are fetched in a single query
3. Currency is checked: request, sender, and receiver must all match
4. Available balance is checked: `sender.balance - sender.pending_hold_amount >= amount`
5. A `Transactions` row is created (type `DEBIT`, status `COMPLETED`)
6. Sender balance is decremented, receiver balance is incremented
7. Everything commits together in one database transaction
8. Response returns the transaction ID, status, and reference reason

## How a Hold Works

`Hold_service` (in `app/services/holds.py`) implements the authorization-hold pattern used by card networks:

1. **Create** — reserve funds against an account (`pending_hold_amount` goes up) without moving the ledger balance; deduplicated by `Idempotency-Key`
2. **Capture** — settle the hold: write a `Transactions` + `LedgerEntry`, debit the account balance, and release the reserved amount
3. **Release** — cancel the hold and free up the reserved amount without ever touching the balance

Each step locks the relevant account/hold rows for the duration of its transaction to keep concurrent requests safe.

## Getting Started

### Option A: Docker Compose (recommended)

This spins up the API, PostgreSQL, Redis, and an Nginx reverse proxy together.

```bash
docker compose up --build
```

- API: `http://localhost:8000`
- Through Nginx: `http://localhost:80`
- Swagger UI: `http://localhost:8000/docs`

### Option B: Local Python environment

**1. Create and activate a virtual environment**

```bash
python -m venv .venv
# Windows
.\.venv\Scripts\activate
# macOS/Linux
source .venv/bin/activate
```

**2. Install dependencies**

```bash
pip install -r req.txt
```

**3. Start PostgreSQL and Redis**

Make sure PostgreSQL is available on `localhost:5432` and Redis on `localhost:6379` (or update the environment variables below to point elsewhere).

**4. Configure environment variables**

Create a `.env` file in the project root:

```env
DATABASE_URL=postgresql+asyncpg://postgres:postgres@localhost:5432/transactions
REDIS_URL=redis://localhost:6379/0
SECRET_KEY=change-this-secret
```

**5. Run the app**

```bash
uvicorn app.main:app --host 127.0.0.1 --port 8004 --reload
```

**6. Open the docs**

```
http://127.0.0.1:8004/docs
```

## Running Tests

```bash
pytest
```

## API Endpoints

Full request/response schemas are available in Swagger UI at `/docs`. Summary below:

### Auth
| Method | Endpoint | Description |
|---|---|---|
| POST | `/api/auth/register` | Register a new user |
| POST | `/api/auth/token` | Log in and receive a JWT |
| GET | `/api/auth/me` | Get current authenticated user |

### Users
| Method | Endpoint | Description |
|---|---|---|
| POST | `/api/users` | Create a user |
| GET | `/api/users/{user_id}` | Get a user by ID |
| GET | `/api/users/{user_id}/dashboard` | Get user dashboard summary |
| DELETE | `/api/users/{user_id}` | Delete a user |

### Accounts
| Method | Endpoint | Description |
|---|---|---|
| POST | `/api/accounts` | Create an account |
| GET | `/api/accounts/user/{user_id}` | List a user's accounts |
| GET | `/api/accounts/{account_id}` | Get an account by ID |
| PATCH | `/api/accounts/{account_id}` | Update account status |
| DELETE | `/api/accounts/{account_id}` | Delete an account |

### Transactions
*(paths relative to wherever this router is mounted in `app/main.py`, likely under `/api/transactions`)*

| Method | Endpoint | Description |
|---|---|---|
| POST | `/deposit` | Credit an account (requires `Idempotency-Key` header) |
| POST | `/transfer` | Move funds between two accounts (requires `Idempotency-Key` header) |
| GET | `/{transaction_id}` | Get a single transaction |
| GET | `/account/{account_id}` | List recent transactions for an account |
| GET | `/search` | Search transactions by reference and/or account |
| GET | `/accounts/{account_id}` | Get an account's balance and available balance |

### Holds
Implemented in `app/services/holds.py` — create, capture, release, and list holds against an account, each governed by the available-balance and locking rules described above. See `/docs` for the exact route paths, which live in the holds router.

## Screenshots

| | |
|---|---|
| **Auth** ![Swagger Auth](docs/swagger-auth.png) | **Health** ![Swagger Health](docs/swagger-health.png) |
| **Users** ![Swagger Users](docs/swagger-users.png) | **Accounts** ![Swagger Accounts](docs/swagger-accounts.png) |
| **Holds** ![Swagger Holds](docs/swagger-holds.png) | **Transactions** ![Swagger Transactions](docs/swagger-transactions.png) |

## Project Structure

```
.
├── app/
│   ├── api/
│   │   └── endpoints/
│   │       └── transactions_v2.py   # deposit, transfer, lookup, search
│   ├── services/
│   │   ├── account_service.py       # account create/read/status/delete
│   │   ├── user_service.py          # user create/read/dashboard/delete, auth
│   │   ├── holds.py                 # Hold_service: create/capture/release
│   │   └── auth_service.py
│   ├── models.py                    # SQLAlchemy models (Accounts, Transactions, Hold, ...)
│   ├── schemas.py                   # Pydantic request/response schemas
│   ├── deps.py                      # shared dependencies (e.g. get_db)
│   └── main.py                      # FastAPI app + router registration
├── docs/               # Swagger screenshots used in this README
├── Dockerfile
├── docker-compose.yml
├── nginx.conf
└── req.txt             # Python dependencies
```

## License

*Add a license (e.g. MIT) if you intend this to be open source.*
