from datetime import timedelta
from uuid import uuid4

import pytest

from backend.app.core.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password
)


PASSWORD = "ExampleTestPassword123"


def test_password_is_hashed_with_argon2():

    hashed_password = hash_password(PASSWORD)

    assert hashed_password != PASSWORD
    assert hashed_password.startswith("$argon2id$")


def test_password_verification():

    hashed_password = hash_password(PASSWORD)

    assert verify_password(PASSWORD, hashed_password)
    assert not verify_password("WrongPassword12345", hashed_password)


def test_access_token_round_trip():

    user_id = uuid4()

    assert decode_access_token(create_access_token(user_id)) == user_id


def test_expired_token_is_rejected():

    token = create_access_token(
        uuid4(),
        expires_delta=timedelta(minutes=-1)
    )

    with pytest.raises(ValueError):
        decode_access_token(token)


def test_invalid_token_is_rejected():

    with pytest.raises(ValueError):
        decode_access_token("not-a-real-token")


def test_me_requires_login(client):

    assert client.get("/api/v1/auth/me").status_code == 401
