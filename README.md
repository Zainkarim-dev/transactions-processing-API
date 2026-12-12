# Pocket Ledger

**A personal-finance sandbox for exploring account balances, transfers, holds, and ledger activity.**

Pocket Ledger pairs a React dashboard with a FastAPI transactions API. Create
demo accounts in different currencies, add simulated funds, move money between
matching accounts, and inspect the resulting activity. It is designed as a
local learning and portfolio project—not as a bank, payment service, or place
to store real financial data.

> **Sandbox only:** transactions do not move real money. The API is not ready
> for public or production use; in particular, its account and transaction
> routes need server-side user-ownership authorization before being exposed to
> untrusted users.

## What you can do

- View account and available balances, grouped by currency rather than adding
  unlike currencies together.
- Open USD, EUR, GBP, CAD, and AUD demo accounts.
- Add simulated funds and transfer between accounts in the same currency.
- Review recent activity and search transaction notes, references, or currency.
- Explore the API's idempotency, ledger, and authorization-hold concepts in
  Swagger.

## Built with

| Area | Technology |
|---|---|
| Web dashboard | React, TypeScript, Vite |
| API | FastAPI, Python 3.11 |
| Persistence | PostgreSQL, SQLAlchemy async, asyncpg |
| Cache and rate limits | Redis |
| Authentication | JWT (PyJWT), Argon2 password hashing |
| Local stack | Docker Compose, Nginx |

## Run the full app

1. Copy `.env.example` to `.env`.
2. Replace `POSTGRES_PASSWORD` and `SECRET_KEY` with local development values.
   The signing secret must be at least 32 characters. Keep `.env` private.
3. Start the stack:

   ```bash
   docker compose up --build
   ```

4. Open:
   - **Pocket Ledger:** <http://localhost/>
   - **API documentation:** <http://localhost:8000/docs>

Create a profile, open an account, and add demo funds to see balances and
activity populate. Create a second account in the same currency to try an
internal transfer.

## Run the services separately

### API

Set up PostgreSQL and Redis, then configure the root `.env` file. Its sample
database URL targets local services on ports 5432 and 6379.

```powershell
python -m venv .venv
.\.venv\Scripts\activate
python -m pip install -r requirements-lock.txt
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

### Web dashboard

Node.js 22 or newer is recommended.

```powershell
cd frontend
npm.cmd ci
npm.cmd run dev
```

Open the Vite URL shown in the terminal (normally <http://localhost:5173/>).
Vite forwards `/api` requests to `http://localhost:8000`.

## Development checks

Run backend checks from the repository root:

```bash
python -m pip install -r req-dev.txt
ruff check app scripts tests
pytest
pip-audit -r requirements-lock.txt
```

The database regression tests require a disposable PostgreSQL database. Set
`TEST_DATABASE_URL` to its async SQLAlchemy URL; the database name must end in
`_test`, and the test suite creates and drops its tables:

```powershell
$env:TEST_DATABASE_URL = "postgresql+asyncpg://postgres:postgres@localhost:5432/transactions_test"
pytest
```

Without `TEST_DATABASE_URL`, those database tests are skipped. Never point it
at a database containing data you need to keep.

Run frontend checks from `frontend/`:

```powershell
npm.cmd ci
npm.cmd run lint
npm.cmd run build
npm.cmd audit --audit-level=high
```

GitHub Actions runs the backend lint, tests, and dependency audit along with
the frontend lint and production build. Dependabot checks Python and GitHub
Actions dependencies monthly. See [CONTRIBUTING.md](CONTRIBUTING.md) for the
development workflow and [CHANGELOG.md](CHANGELOG.md) for project updates.

## API overview

All routes are prefixed with `/api`.

| Area | Routes |
|---|---|
| Authentication | `POST /auth/register`, `POST /auth/token`, `GET /auth/me` |
| Users | `POST /users`, `GET /users/{id}`, `GET /users/{id}/dashboard` |
| Accounts | `POST /accounts`, `GET /accounts/user/{user_id}` |
| Transactions | `POST /transactions/deposit`, `POST /transactions/transfer`, `GET /transactions/account/{account_id}` |
| Holds | Create, retrieve, capture, release, and list account holds under `/holds` |
| Health | `GET /health` |

Deposits and transfers require an `Idempotency-Key`. Hold operations reserve
available funds; capturing or releasing a hold updates the account balance and
hold state. See `/docs` for the complete request and response schemas.
