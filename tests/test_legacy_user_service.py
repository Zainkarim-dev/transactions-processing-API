import asyncio

from app.schemas import UserCreate
from app.services.auth_service import AuthService
from app.services.user_services import UserService


class FakeSession:
    def add(self, instance):
        self.added_instance = instance

    async def commit(self):
        pass

    async def refresh(self, instance):
        pass


def test_legacy_user_service_hashes_password_before_persisting():
    session = FakeSession()
    payload = UserCreate(
        name="Test User",
        email="test@example.com",
        password="a sufficiently long password",
    )

    user = asyncio.run(UserService.create_user(session, payload))

    assert user is session.added_instance
    assert user.password != payload.password
    assert asyncio.run(AuthService.verify_password(payload.password, user.password))
