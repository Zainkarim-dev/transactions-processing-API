from decimal import Decimal
import uuid

import pytest
from pydantic import ValidationError

from app.schemas import AccountCreate, DebitRequest, TransactionRequest


def test_account_currency_is_normalized():
    account = AccountCreate(user_id=uuid.uuid4(), currency="usd")

    assert account.currency == "USD"


def test_debit_amount_must_be_positive():
    with pytest.raises(ValidationError):
        DebitRequest(
            account_id=uuid.uuid4(),
            amount=Decimal("0"),
            currency="USD",
            reference_reason="test",
        )


def test_transaction_requires_idempotency_key():
    with pytest.raises(ValidationError):
        TransactionRequest(
            sender_account_id=uuid.uuid4(),
            receiver_account_id=uuid.uuid4(),
            reference="test-reference",
            reference_reason="test",
            currency="USD",
            amount=Decimal("1.00"),
        )
