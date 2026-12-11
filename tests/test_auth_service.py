import asyncio

from app.api.endpoints.auth import create_access_token, decode_token
from app.services.auth_service import AuthService


def test_access_token_round_trips_and_invalid_tokens_are_rejected():
    token = create_access_token({"sub": "test-user"})

    assert decode_token(token)["sub"] == "test-user"
    assert decode_token("not-a-valid-token") is None


def test_password_hash_verifies_only_matching_password():
    hashed_password = asyncio.run(AuthService.hash_password("correct horse battery staple"))

    assert hashed_password != "correct horse battery staple"
    assert asyncio.run(
        AuthService.verify_password("correct horse battery staple", hashed_password)
    )
    assert not asyncio.run(AuthService.verify_password("wrong password", hashed_password))
