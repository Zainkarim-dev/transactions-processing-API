from datetime import datetime, timezone
from decimal import Decimal
import uuid
from sqlalchemy import ForeignKey, Index, Numeric, String, DateTime
from sqlalchemy.orm import relationship, Mapped, mapped_column
from app.db import Base
from enum import Enum as pyenum

class User(Base):
    __tablename__ = "users"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, nullable=False, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    email: Mapped[str] = mapped_column(String(100), nullable=False, unique=True)
    password: Mapped[str] = mapped_column(String(100), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc)
    )
    is_active: Mapped[bool] = mapped_column(nullable=False, default=True)
    accounts: Mapped[list["Accounts"]] = relationship("Accounts", back_populates="user")

class AccountStatus(pyenum):
    ACTIVE = "active"
    INACTIVE = "inactive"
    CLOSED = "closed"

class transactionType(pyenum):
    CREDIT = "credit"
    DEBIT = "debit"

class TransactionStatus(pyenum):
    PENDING = "pending"
    COMPLETED = "completed"
    FAILED = "failed"

class HoldingStatus(pyenum):
    PENDING = "pending"
    COMPLETED = "completed"
    FAILED = "failed"


class Accounts(Base):
    __tablename__ = "accounts"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, nullable=False, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), nullable=False)
    currency: Mapped[str] = mapped_column(String(4), nullable=False)
    balance: Mapped[Decimal] = mapped_column(Numeric(precision=12, scale=2), nullable=False, default=0)
    pending_hold_amount: Mapped[Decimal] = mapped_column(Numeric(precision=12, scale=2), nullable=False, default=0)
    status: Mapped[str] = mapped_column(String(10), nullable=False, default="active")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc)
    )
    user: Mapped[User] = relationship("User", back_populates="accounts")
    transactions: Mapped[list["Transactions"]] = relationship("Transactions", back_populates="account")

class Transactions(Base):
    __tablename__ = "transactions"
    __table_args__ = (
        Index("ix_transactions_account_id_created_at", "account_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, nullable=False, default=uuid.uuid4)
    idempotency_key: Mapped[str] = mapped_column(String(36), nullable=False, unique=True)
    reference: Mapped[str] = mapped_column(String(36), nullable=False, unique=True)
    reference_reason: Mapped[str] = mapped_column(String(100), nullable=False)
    currency: Mapped[str] = mapped_column(String(4), nullable=False)
    account_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("accounts.id"), nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(precision=12, scale=2), nullable=False)
    type: Mapped[str] = mapped_column(String(10), nullable=False)
    status: Mapped[str] = mapped_column(String(10), nullable=False, default="pending")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc)
    )

    account: Mapped["Accounts"] = relationship("Accounts", back_populates="transactions")
    ledgerentries: Mapped[list["LedgerEntry"]] = relationship("LedgerEntry", back_populates="transaction")
    holds: Mapped[list["Hold"]] = relationship("Hold", back_populates="transaction")

class LedgerEntry(Base):
    __tablename__ = "ledgerentry"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, nullable=False, default=uuid.uuid4)
    transaction_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("transactions.id"), nullable=False)
    account_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("accounts.id"), nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(precision=12, scale=2), nullable=False)
    type: Mapped[str] = mapped_column(String(10), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc)
    )

    transaction: Mapped["Transactions"] = relationship("Transactions", back_populates="ledgerentries")

class Hold(Base):
    __tablename__ = "holds"
    __table_args__ = (
        Index("uq_holds_idempotency_key", "idempotency_key", unique=True),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, nullable=False, default=uuid.uuid4)
    transaction_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("transactions.id"), nullable=True)
    idempotency_key: Mapped[str | None] = mapped_column(String(36), nullable=True)
    account_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("accounts.id"), nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(precision=12, scale=2), nullable=False)
    status: Mapped[str] = mapped_column(String(10), nullable=False, default="pending")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc)
    )

    transaction: Mapped["Transactions"] = relationship("Transactions", back_populates="holds")

class OutboxEvent(Base):
    __tablename__ = "outbox_events"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, nullable=False, default=uuid.uuid4)
    event_type: Mapped[str] = mapped_column(String(50), nullable=False)
    payload: Mapped[str] = mapped_column(String, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc)
    )
    