import base64
import json
from datetime import timedelta

import jwt
import pytest

from taskflow.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)

SECRET = "test-secret-change-me-0123456789abcdef"


def test_hash_password_not_equal_password() -> None:
    password_value = "test123"
    password_hash = hash_password(password_value)
    assert password_hash != password_value


@pytest.mark.parametrize(
    ("password", "password_hash", "expected_result"),
    [
        pytest.param("test123", hash_password("test123"), True, id="correct_hash_password"),
        pytest.param("test123", hash_password("unknown_hash"), False, id="incorrect_hash_password"),
    ],
)
def test_verify_password(password: str, password_hash: str, expected_result: bool) -> None:
    assert verify_password(password, password_hash) == expected_result


def test_hash_same_password() -> None:
    password_value = "test123"
    password_hash1 = hash_password(password_value)
    password_hash2 = hash_password(password_value)
    assert password_hash1 == password_hash2
    assert verify_password(password_value, password_hash1)
    assert verify_password(password_value, password_hash2)


def test_create_decode_access_token() -> None:
    user_id = 1
    token = create_access_token(user_id, SECRET, timedelta(minutes=10))
    assert decode_access_token(token, SECRET) == user_id


def test_other_secret_with_decode_access_token() -> None:
    other_secret = "other-secret-change-me-0123456789abcdef"
    token = create_access_token(1, SECRET, timedelta(minutes=10))
    with pytest.raises(jwt.InvalidSignatureError):
        decode_access_token(token, other_secret)


def test_expired_access_token() -> None:
    token = create_access_token(1, SECRET, timedelta(seconds=-1))
    with pytest.raises(jwt.ExpiredSignatureError):
        decode_access_token(token, SECRET)


def test_decode_access_token_without_expiration() -> None:
    token = jwt.encode({"sub": "1"}, SECRET, algorithm="HS256")
    with pytest.raises(jwt.MissingRequiredClaimError):
        decode_access_token(token, SECRET)


def test_decode_access_token_with_fake_payload() -> None:
    token = create_access_token(1, SECRET, timedelta(minutes=10))
    header, _, signature = token.split(".")
    fake_payload = (
        base64.urlsafe_b64encode(json.dumps({"sub": "2", "exp": 9999999999}).encode())
        .decode()
        .rstrip("=")
    )
    forged = f"{header}.{fake_payload}.{signature}"
    with pytest.raises(jwt.InvalidSignatureError):
        decode_access_token(forged, SECRET)
