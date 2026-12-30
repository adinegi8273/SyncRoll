from datetime import datetime, timedelta, timezone
from uuid import UUID

import jwt
from pwdlib import PasswordHash

from backend.app.core.config import settings


ALGORITHM = "HS256"

password_hasher = PasswordHash.recommended()

DUMMY_HASH = password_hasher.hash(
    "dummy-password-not-for-login"
)


def hash_password(password: str) -> str:
    return password_hasher.hash(password)


def verify_password(
    plain_password: str,
    hashed_password: str
) -> bool:

    return password_hasher.verify(
        plain_password,
        hashed_password
    )


def create_access_token(
    user_id: UUID,
    expires_delta: timedelta | None = None
) -> str:

    now = datetime.now(timezone.utc)

    if expires_delta is None:
        expires_delta = timedelta(
            minutes=settings.jwt_access_token_expire_minutes
        )

    payload = {
        "sub": str(user_id),
        "iat": now,
        "exp": now + expires_delta,
        "iss": settings.jwt_issuer,
        "aud": settings.jwt_audience,
        "token_type": "access"
    }

    return jwt.encode(
        payload,
        settings.jwt_secret_key.get_secret_value(),
        algorithm=ALGORITHM
    )


def decode_access_token(token: str) -> UUID:

    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret_key.get_secret_value(),
            algorithms=[ALGORITHM],
            issuer=settings.jwt_issuer,
            audience=settings.jwt_audience,
            options={
                "require": [
                    "sub",
                    "iat",
                    "exp",
                    "iss",
                    "aud",
                    "token_type"
                ]
            }
        )

        if payload["token_type"] != "access":
            raise ValueError("Invalid token type")

        return UUID(payload["sub"])

    except (jwt.InvalidTokenError, ValueError, TypeError):
        raise ValueError("Invalid or expired token") from None