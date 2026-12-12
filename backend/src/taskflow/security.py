import hashlib
import secrets
import jwt
from pwdlib import PasswordHash
from datetime import datetime, timedelta, timezone

password_hash = PasswordHash.recommended()
DUMMY_HASH = password_hash.hash("dummy")


def hash_password(password: str) -> str:
    return password_hash.hash(password)


def verify_password(password: str, hashed: str) -> bool:
    return password_hash.verify(password, hashed)


def create_access_token(user_id: int, secret: str, expires_delta: timedelta) -> str:
    exp = datetime.now(timezone.utc) + expires_delta
    return jwt.encode({"sub": str(user_id), "exp": exp}, secret, algorithm="HS256")


def decode_access_token(token: str, secret: str) -> int:
    payload = jwt.decode(token, secret, algorithms=["HS256"], options={"require": ["sub", "exp"]})
    return int(payload["sub"])


def generate_refresh_token() -> str:
    return secrets.token_urlsafe(32)


def hash_refresh_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()
