import os

os.environ.setdefault(
    "DATABASE_URL",
    "postgresql+asyncpg://postgres:postgres@localhost:5432/transactions",
)
os.environ.setdefault("SECRET_KEY", "test-secret-key-for-unit-tests-only-32-chars")
