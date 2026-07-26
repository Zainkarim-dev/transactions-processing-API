from decimal import Decimal
from enum import Enum
from pydantic import BaseModel, Field, field_validator, EmailStr
import uuid
from datetime import datetime

class UserCreate(BaseModel):
    name: str
    email: EmailStr
    password: str = Field(..., min_length=8, max_length=100)

class UserResponse(BaseModel):
    id: uuid.UUID
    name: str
    email: EmailStr
    created_at: datetime
    is_active: bool

    class Config:
        from_attributes = True

class TokenResponse(BaseModel):
    access_token: str
    token_type: str

class UserDashboardResponse(BaseModel):
    user_id: uuid.UUID
    name: str
    email: EmailStr
    total_net_worth: Decimal
    accounts: list["AccountResponse"]

    class Config:
        from_attributes = True

class AccountCreate(BaseModel):
    user_id: uuid.UUID
    currency: str = Field(..., max_length=4)

    @field_validator("currency")
    @classmethod
    def uppercase_currency(cls, value):
        return value.upper()

class AccountResponse(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    currency: str
    balance: Decimal
    available_balance: Decimal
    status: str
    created_at: datetime

    class Config:
        from_attributes = True

class UpdateAccountRequestStatus(BaseModel):
    status: str = Field(..., max_length=10)

class TransactionRequest(BaseModel):
    sender_account_id: uuid.UUID
    receiver_account_id: uuid.UUID
    idempotency_key: str = Field(..., max_length=36)
    reference: str = Field(..., max_length=36)
    reference_reason: str = Field(..., max_length=100)
    currency: str = Field(..., max_length=4)
    amount: Decimal = Field(..., gt=0)

    @field_validator("currency")
    @classmethod
    def uppercase_currency(cls, value):
        return value.upper()

class TransactionResponse(BaseModel):
    transaction_id: uuid.UUID
    status: str
    reference_reason: str
    created_at: datetime

    class Config:
        from_attributes = True

class TransactionDetailResponse(BaseModel):
    transaction_id: uuid.UUID
    account_id: uuid.UUID
    amount: Decimal
    type: str
    status: str
    currency: str
    reference: str
    reference_reason: str
    created_at: datetime

    class Config:
        from_attributes = True

class DebitRequest(BaseModel):
    account_id: uuid.UUID
    amount: Decimal = Field(..., gt=Decimal("0.00"), max_digits=12, decimal_places=4)
    currency: str = Field(..., max_length=4)
    reference_reason: str = Field(..., max_length=100)

class HoldRequest(BaseModel):
    account_id: uuid.UUID
    amount: Decimal = Field(..., gt=Decimal("0.00"), max_digits=12, decimal_places=4)
    currency: str = Field(..., max_length=4)
    reference_reason: str = Field(..., max_length=100)

class HoldResponse(BaseModel):
    hold_id: uuid.UUID
    status: str
    created_at: datetime

    class Config:
        from_attributes = True

class HoldingRequest(HoldRequest):
    pass

class HoldingResponse(HoldResponse):
    pass

class HoldStatus(str, Enum):
    PENDING = "pending"
    COMPLETED = "completed"
    FAILED = "failed"
