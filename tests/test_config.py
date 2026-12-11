import pytest
from pydantic import ValidationError

from app.config import Settings


def test_settings_reject_a_short_signing_secret():
    with pytest.raises(ValidationError):
        Settings(
            database_url="postgresql+asyncpg://postgres:postgres@localhost:5432/transactions",
            secret_key="short-secret",
        )
