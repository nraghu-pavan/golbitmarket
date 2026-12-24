"""Password hashing, signed sessions, and authenticated customer dependencies."""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import time

from fastapi import Depends, Header, HTTPException
from sqlalchemy.orm import Session

from . import config
from .db import get_db
from .models import User

PASSWORD_ITERATIONS = 310_000


def hash_password(password: str) -> str:
    if len(password) < 12:
        raise ValueError("Password must be at least 12 characters.")
    salt = os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, PASSWORD_ITERATIONS)
    return f"pbkdf2_sha256${PASSWORD_ITERATIONS}${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        algorithm, rounds, salt, digest = stored.split("$", 3)
        if algorithm != "pbkdf2_sha256":
            return False
        actual = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), int(rounds))
        return hmac.compare_digest(actual.hex(), digest)
    except (ValueError, TypeError):
        return False


def _sign(payload: bytes) -> str:
    return hmac.new(config.SECRET_KEY.encode(), payload, hashlib.sha256).hexdigest()


def make_token(user: User) -> tuple[str, int]:
    exp = int(time.time()) + config.TOKEN_TTL_HOURS * 3600
    body = base64.urlsafe_b64encode(
        json.dumps({"sub": user.id, "exp": exp, "pwd": user.password_hash[:24]}).encode()
    ).decode()
    return f"{body}.{_sign(body.encode())}", exp


def token_user_id(token: str | None) -> int | None:
    if not token or "." not in token:
        return None
    body, signature = token.rsplit(".", 1)
    if not hmac.compare_digest(signature, _sign(body.encode())):
        return None
    try:
        data = json.loads(base64.urlsafe_b64decode(body.encode()))
        return int(data["sub"]) if data.get("exp", 0) > time.time() else None
    except (ValueError, TypeError, KeyError, json.JSONDecodeError):
        return None


def _bearer(authorization: str | None) -> str | None:
    if authorization and authorization.lower().startswith("bearer "):
        return authorization[7:].strip()
    return None


def current_user(
    authorization: str | None = Header(default=None), db: Session = Depends(get_db)
) -> User:
    user_id = token_user_id(_bearer(authorization))
    user = db.get(User, user_id) if user_id else None
    if user is None or user.verified_at is None:
        raise HTTPException(status_code=401, detail="Login required")
    token = _bearer(authorization)
    if token is None or not _token_matches_password(token, user.password_hash):
        raise HTTPException(status_code=401, detail="Session expired")
    return user


def _token_matches_password(token: str, password_hash: str) -> bool:
    body = token.rsplit(".", 1)[0]
    try:
        data = json.loads(base64.urlsafe_b64decode(body.encode()))
        return hmac.compare_digest(str(data.get("pwd", "")), password_hash[:24])
    except (ValueError, TypeError, json.JSONDecodeError):
        return False


def require_admin(user: User = Depends(current_user)) -> User:
    """Compatibility dependency for authenticated customer-owned routes."""
    return user


def require_operator(user: User = Depends(current_user)) -> User:
    if not user.is_admin:
        raise HTTPException(status_code=403, detail="Administrator access required.")
    return user


def require_reader(user: User = Depends(current_user)) -> User:
    return user
