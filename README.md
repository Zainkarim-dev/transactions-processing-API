# Transactions App

A FastAPI-based transaction management application with user, account, transaction, hold, and auth support.

## Overview

- **FastAPI** backend
- **PostgreSQL** for persistence
- **Redis** for caching
- **JWT auth** for secure access
- **Swagger UI** available at `/docs`

## Local Setup

### 1. Create and activate the venv

```powershell
python -m venv .venv
.\.venv\Scripts\activate
```

### 2. Install dependencies

```powershell
pip install -r req.txt
```

### 3. Run PostgreSQL and Redis locally

Ensure PostgreSQL is running on `localhost:5432` and Redis on `localhost:6379`.

### 4. Start the app

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8004
```

### 5. Open Swagger UI

Browse to:

```text
http://127.0.0.1:8004/docs
```

## API Endpoints

### Auth

- `POST /api/auth/register` - Register new user
- `POST /api/auth/token` - Login and receive JWT
- `GET /api/auth/me` - Current user info

### Users

- `POST /api/users` - Create user
- `GET /api/users/{user_id}` - Get user
- `GET /api/users/{user_id}/dashboard` - User dashboard
- `DELETE /api/users/{user_id}` - Delete user

### Accounts

- `POST /api/accounts` - Create account
- `GET /api/accounts/user/{user_id}` - User accounts
- `GET /api/accounts/{account_id}` - Get account
- `PATCH /api/accounts/{account_id}` - Update account status
- `DELETE /api/accounts/{account_id}` - Delete account

## Screenshot

### Auth

![Swagger Auth](docs/swagger-auth.png)

### Health

![Swagger Health](docs/swagger-health.png)

### Users

![Swagger Users](docs/swagger-users.png)

### Accounts

![Swagger Accounts](docs/swagger-accounts.png)

### Holds

![Swagger Holds](docs/swagger-holds.png)

### Transactions

![Swagger Transactions](docs/swagger-transactions.png)
