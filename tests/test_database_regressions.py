import asyncio
import uuid
from decimal import Decimal

import pytest
from fastapi import HTTPException
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.api.endpoints import transactions_v2
from app.api.endpoints.auth import decode_token, login
from app.models import Accounts, Hold, LedgerEntry, OutboxEvent, Transactions, User
from app.schemas import DebitRequest, HoldRequest, TransactionRequest
from app.services.auth_service import AuthService
from app.services import holds as holds_service_module
from app.services.holds import Hold_service


class ObservedSession(AsyncSession):
    def __init__(self, *args, observed_account_id=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.observed_account_id = observed_account_id
        self.account_select_started = asyncio.Event()
        self.account_select_returned = asyncio.Event()

    async def execute(self, statement, params=None, **kwargs):
        observes_account = False
        if (
            self.observed_account_id is not None
            and getattr(statement, "is_select", False)
            and "from accounts" in str(statement).lower()
        ):
            parameters = statement.compile().params.values()
            observes_account = any(
                str(value) == str(self.observed_account_id) for value in parameters
            )
        if observes_account:
            self.account_select_started.set()
        result = await super().execute(statement, params, **kwargs)
        if observes_account:
            self.account_select_returned.set()
        return result


async def create_accounts(
    db: AsyncSession, balances: list[Decimal]
) -> list[Accounts]:
    user = User(
        name="Integration Test",
        email=f"{uuid.uuid4().hex}@example.test",
        password="not-used-in-this-test",
    )
    db.add(user)
    await db.flush()
    accounts = [
        Accounts(user_id=user.id, currency="USD", balance=balance)
        for balance in balances
    ]
    db.add_all(accounts)
    await db.commit()
    return accounts


async def assert_event_does_not_fire_before_unlock(event: asyncio.Event) -> bool:
    try:
        await asyncio.wait_for(event.wait(), timeout=0.2)
    except asyncio.TimeoutError:
        return False
    return True


@pytest.mark.anyio
async def test_login_loads_user_from_database(db_session):
    password = "correct horse battery staple"
    user = User(
        name="Login Test",
        email=f"{uuid.uuid4().hex}@example.test",
        password=await AuthService.hash_password(password),
    )
    db_session.add(user)
    await db_session.commit()

    form = OAuth2PasswordRequestForm(
        username=user.email,
        password=password,
        scope="",
    )
    token = await login(form, db_session)

    assert decode_token(token.access_token)["sub"] == str(user.id)


@pytest.mark.anyio
async def test_deposit_idempotency_replay_does_not_apply_balance_twice(db_session):
    account = (await create_accounts(db_session, [Decimal("0.00")]))[0]
    key = str(uuid.uuid4())
    payload = DebitRequest(
        account_id=account.id,
        amount=Decimal("25.00"),
        currency="USD",
        reference_reason="test deposit",
    )

    first = await transactions_v2.deposit(payload, key, db_session)
    replay = await transactions_v2.deposit(payload, key, db_session)

    assert replay.transaction_id == first.transaction_id
    assert await db_session.scalar(select(Accounts.balance).where(Accounts.id == account.id)) == Decimal("25.00")
    assert await db_session.scalar(select(func.count()).select_from(Transactions)) == 1
    assert await db_session.scalar(select(func.count()).select_from(LedgerEntry)) == 1


@pytest.mark.anyio
async def test_transfer_idempotency_replay_does_not_transfer_twice(db_session):
    sender, receiver = await create_accounts(
        db_session, [Decimal("100.00"), Decimal("0.00")]
    )
    key = str(uuid.uuid4())
    payload = TransactionRequest(
        sender_account_id=sender.id,
        receiver_account_id=receiver.id,
        idempotency_key=key,
        reference=str(uuid.uuid4()),
        reference_reason="test transfer",
        currency="USD",
        amount=Decimal("20.00"),
    )

    first = await transactions_v2.transfer(payload, key, db_session)
    replay = await transactions_v2.transfer(payload, key, db_session)

    assert replay.transaction_id == first.transaction_id
    balances = (
        await db_session.execute(
            select(Accounts.id, Accounts.balance).order_by(Accounts.id)
        )
    ).all()
    assert sum((balance for _, balance in balances), Decimal("0.00")) == Decimal("100.00")
    assert await db_session.scalar(select(func.count()).select_from(Transactions)) == 1
    assert await db_session.scalar(select(func.count()).select_from(LedgerEntry)) == 2


@pytest.mark.anyio
async def test_concurrent_idempotency_collision_returns_original_transaction(
    db_session, test_engine, monkeypatch
):
    first_account, second_account = await create_accounts(
        db_session, [Decimal("0.00"), Decimal("0.00")]
    )
    key = str(uuid.uuid4())
    initial_query_barrier = asyncio.Barrier(2)
    locked_query_barrier = asyncio.Barrier(2)
    lookup_counts = {}
    recovery_count = 0
    original_lookup = transactions_v2._get_transaction_by_idempotency_key
    original_recovery = transactions_v2._recover_idempotent_transaction

    async def synchronized_lookup(db, idempotency_key):
        result = await original_lookup(db, idempotency_key)
        if result is None and idempotency_key == key:
            count = lookup_counts.get(id(db), 0) + 1
            lookup_counts[id(db)] = count
            if count == 1:
                await initial_query_barrier.wait()
            elif count == 2:
                await locked_query_barrier.wait()
        return result

    async def count_recovery(db, idempotency_key):
        nonlocal recovery_count
        recovery_count += 1
        return await original_recovery(db, idempotency_key)

    monkeypatch.setattr(
        transactions_v2, "_get_transaction_by_idempotency_key", synchronized_lookup
    )
    monkeypatch.setattr(
        transactions_v2, "_recover_idempotent_transaction", count_recovery
    )
    session_factory = async_sessionmaker(test_engine, expire_on_commit=False)

    async def submit(account: Accounts):
        payload = DebitRequest(
            account_id=account.id,
            amount=Decimal("10.00"),
            currency="USD",
            reference_reason="concurrent replay",
        )
        async with session_factory() as session:
            return await transactions_v2.deposit(payload, key, session)

    results = await asyncio.gather(submit(first_account), submit(second_account))

    assert results[0].transaction_id == results[1].transaction_id
    assert recovery_count == 1
    assert await db_session.scalar(select(func.count()).select_from(Transactions)) == 1
    balances = (
        await db_session.execute(select(Accounts.balance).order_by(Accounts.id))
    ).scalars().all()
    assert sum(balances, Decimal("0.00")) == Decimal("10.00")


@pytest.mark.anyio
async def test_deposit_waits_for_account_lock_and_rechecks_status(db_session, test_engine):
    account = (await create_accounts(db_session, [Decimal("0.00")]))[0]
    holder_factory = async_sessionmaker(test_engine, expire_on_commit=False)
    observed_factory = async_sessionmaker(
        test_engine,
        class_=ObservedSession,
        expire_on_commit=False,
        observed_account_id=account.id,
    )
    holder = holder_factory()
    deposit_session = observed_factory()
    task = None
    try:
        await holder.begin()
        locked_account = (
            await holder.execute(
                select(Accounts)
                .where(Accounts.id == account.id)
                .with_for_update()
            )
        ).scalars().one()
        payload = DebitRequest(
            account_id=account.id,
            amount=Decimal("10.00"),
            currency="USD",
            reference_reason="locked deposit",
        )
        task = asyncio.create_task(
            transactions_v2.deposit(payload, str(uuid.uuid4()), deposit_session)
        )
        await asyncio.wait_for(deposit_session.account_select_started.wait(), timeout=2)
        select_returned_before_unlock = await assert_event_does_not_fire_before_unlock(
            deposit_session.account_select_returned
        )
        locked_account.status = "inactive"
        await holder.commit()
        try:
            await asyncio.wait_for(task, timeout=5)
        except HTTPException as error:
            assert error.status_code == 400
        else:
            pytest.fail("Deposit proceeded after its account was deactivated")

        assert not select_returned_before_unlock
        account_after = await db_session.get(Accounts, account.id)
        await db_session.refresh(account_after)
        assert account_after.balance == Decimal("0.00")
        assert await db_session.scalar(select(func.count()).select_from(Transactions)) == 0
    finally:
        if holder.in_transaction():
            await holder.rollback()
        if task is not None and not task.done():
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
        await deposit_session.close()
        await holder.close()


@pytest.mark.anyio
async def test_transfer_waits_for_sender_lock_before_checking_balance(
    db_session, test_engine
):
    sender, receiver = await create_accounts(
        db_session, [Decimal("100.00"), Decimal("0.00")]
    )
    holder_factory = async_sessionmaker(test_engine, expire_on_commit=False)
    observed_factory = async_sessionmaker(
        test_engine,
        class_=ObservedSession,
        expire_on_commit=False,
        observed_account_id=sender.id,
    )
    holder = holder_factory()
    transfer_session = observed_factory()
    task = None
    try:
        await holder.begin()
        locked_sender = (
            await holder.execute(
                select(Accounts)
                .where(Accounts.id == sender.id)
                .with_for_update()
            )
        ).scalars().one()
        key = str(uuid.uuid4())
        payload = TransactionRequest(
            sender_account_id=sender.id,
            receiver_account_id=receiver.id,
            idempotency_key=key,
            reference=str(uuid.uuid4()),
            reference_reason="locked transfer",
            currency="USD",
            amount=Decimal("80.00"),
        )
        task = asyncio.create_task(
            transactions_v2.transfer(payload, key, transfer_session)
        )
        await asyncio.wait_for(transfer_session.account_select_started.wait(), timeout=2)
        select_returned_before_unlock = await assert_event_does_not_fire_before_unlock(
            transfer_session.account_select_returned
        )
        locked_sender.balance = Decimal("50.00")
        await holder.commit()
        try:
            await asyncio.wait_for(task, timeout=5)
        except HTTPException as error:
            assert error.status_code == 400
        else:
            pytest.fail("Transfer used a stale balance after waiting for the account lock")

        assert not select_returned_before_unlock
        sender_after = await db_session.get(Accounts, sender.id)
        receiver_after = await db_session.get(Accounts, receiver.id)
        await db_session.refresh(sender_after)
        await db_session.refresh(receiver_after)
        assert sender_after.balance == Decimal("50.00")
        assert receiver_after.balance == Decimal("0.00")
        assert await db_session.scalar(select(func.count()).select_from(Transactions)) == 0
    finally:
        if holder.in_transaction():
            await holder.rollback()
        if task is not None and not task.done():
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
        await transfer_session.close()
        await holder.close()


@pytest.mark.anyio
async def test_hold_idempotency_replay_reserves_funds_once(db_session):
    account = (await create_accounts(db_session, [Decimal("100.00")]))[0]
    key = str(uuid.uuid4())
    payload = HoldRequest(
        account_id=account.id,
        amount=Decimal("15.00"),
        currency="USD",
        reference_reason="test hold",
    )

    first = await Hold_service.create_hold(db_session, payload, key)
    replay = await Hold_service.create_hold(db_session, payload, key)

    assert replay.id == first.id
    account_after = await db_session.get(Accounts, account.id)
    assert account_after.pending_hold_amount == Decimal("15.00")
    assert await db_session.scalar(select(func.count()).select_from(Hold)) == 1


@pytest.mark.anyio
async def test_concurrent_hold_idempotency_collision_reserves_funds_once(
    db_session, test_engine, monkeypatch
):
    first_account, second_account = await create_accounts(
        db_session, [Decimal("50.00"), Decimal("50.00")]
    )
    key = str(uuid.uuid4())
    initial_query_barrier = asyncio.Barrier(2)
    locked_query_barrier = asyncio.Barrier(2)
    lookup_counts = {}
    original_lookup = holds_service_module._get_hold_by_idempotency_key

    async def synchronized_lookup(db, idempotency_key):
        result = await original_lookup(db, idempotency_key)
        if result is None and idempotency_key == key:
            count = lookup_counts.get(id(db), 0) + 1
            lookup_counts[id(db)] = count
            if count == 1:
                await initial_query_barrier.wait()
            elif count == 2:
                await locked_query_barrier.wait()
        return result

    monkeypatch.setattr(
        holds_service_module, "_get_hold_by_idempotency_key", synchronized_lookup
    )
    session_factory = async_sessionmaker(test_engine, expire_on_commit=False)

    async def submit(account: Accounts):
        payload = HoldRequest(
            account_id=account.id,
            amount=Decimal("10.00"),
            currency="USD",
            reference_reason="concurrent hold replay",
        )
        async with session_factory() as session:
            return await Hold_service.create_hold(session, payload, key)

    first, second = await asyncio.gather(
        submit(first_account), submit(second_account)
    )

    assert first.id == second.id
    assert await db_session.scalar(select(func.count()).select_from(Hold)) == 1
    await db_session.refresh(first_account)
    await db_session.refresh(second_account)
    assert (
        first_account.pending_hold_amount + second_account.pending_hold_amount
        == Decimal("10.00")
    )


@pytest.mark.anyio
async def test_created_at_defaults_are_evaluated_for_each_insert(db_session):
    async def insert_pair(factory):
        first = factory()
        db_session.add(first)
        await db_session.commit()
        await asyncio.sleep(0.01)
        second = factory()
        db_session.add(second)
        await db_session.commit()
        assert second.created_at > first.created_at
        return first, second

    user, _ = await insert_pair(
        lambda: User(
            name="Timestamp Test",
            email=f"{uuid.uuid4().hex}@example.test",
            password="not-used",
        )
    )
    account, _ = await insert_pair(
        lambda: Accounts(user_id=user.id, currency="USD", balance=Decimal("0.00"))
    )
    transaction, _ = await insert_pair(
        lambda: Transactions(
            idempotency_key=str(uuid.uuid4()),
            reference=str(uuid.uuid4()),
            reference_reason="timestamp test",
            currency="USD",
            account_id=account.id,
            amount=Decimal("1.00"),
            type="credit",
            status="completed",
        )
    )
    await insert_pair(
        lambda: LedgerEntry(
            transaction_id=transaction.id,
            account_id=account.id,
            amount=Decimal("1.00"),
            type="credit",
        )
    )
    await insert_pair(
        lambda: Hold(
            account_id=account.id,
            idempotency_key=str(uuid.uuid4()),
            amount=Decimal("1.00"),
            status="pending",
        )
    )
    await insert_pair(
        lambda: OutboxEvent(event_type="timestamp-test", payload="{}")
    )


@pytest.mark.anyio
async def test_transaction_account_history_index_is_created(test_engine):
    async with test_engine.connect() as connection:
        indexes = (
            await connection.execute(
                text(
                    "SELECT indexname FROM pg_indexes "
                    "WHERE tablename = 'transactions'"
                )
            )
        ).scalars().all()

    assert "ix_transactions_account_id_created_at" in indexes
