from __future__ import annotations

import hashlib
import hmac
import logging
import re
import secrets
from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import auth, config
from ..db import get_db
from ..mail import EmailDeliveryError, send_account_link
from ..models import CashFlow, ImportBatch, Setting, SyncState, Trade, User, utcnow
from ..schemas import (
    ChangePasswordIn,
    ForgotPasswordIn,
    LoginIn,
    RegisterIn,
    ResetPasswordIn,
    TokenIn,
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/auth", tags=["authentication"])

VERIFICATION_TTL = timedelta(hours=24)
RESET_TTL = timedelta(hours=1)
EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _action_link(path: str, token: str) -> str:
    if not config.APP_BASE_URL:
        raise HTTPException(status_code=503, detail="Configure APP_BASE_URL before sending account emails.")
    return f"{config.APP_BASE_URL}/{path}?token={token}"


def _email(value: str) -> str:
    normalized = value.strip().lower()
    if len(normalized) > 254 or not EMAIL_PATTERN.fullmatch(normalized):
        raise HTTPException(status_code=422, detail="Enter a valid email address.")
    return normalized


def _has_unassigned_data(db: Session) -> bool:
    if any((db.scalar(select(func.count()).select_from(model).where(model.owner_id.is_(None))) or 0) > 0
           for model in (Trade, CashFlow, ImportBatch, SyncState)):
        return True
    from ..settings_store import DEFAULTS
    return (db.scalar(select(func.count()).select_from(Setting).where(Setting.key.in_(DEFAULTS))) or 0) > 0


@router.post("/register", status_code=201)
def register(body: RegisterIn, db: Session = Depends(get_db)):
    email = _email(body.email)
    if _has_unassigned_data(db) and not config.INITIAL_OWNER_EMAIL:
        raise HTTPException(
            status_code=503,
            detail="Configure INITIAL_OWNER_EMAIL to assign existing journal data before registration.",
        )
    if config.REGISTRATION_MODE == "admin_approval" and not db.scalar(
        select(User.id).where(User.is_admin.is_(True)).limit(1)
    ):
        raise HTTPException(
            status_code=503,
            detail="Configure INITIAL_OWNER_EMAIL and ADMIN_PASSWORD to create the approving administrator.",
        )
    existing = db.scalar(select(User).where(User.email == email))
    if existing is not None:
        if existing.verified_at is not None:
            raise HTTPException(status_code=409, detail="An account with this email already exists.")
        user = existing
        user.password_hash = auth.hash_password(body.password)
        user.rejected_at = None
    else:
        user = User(
            email=email,
            password_hash=auth.hash_password(body.password),
            package="default",
            account_limit=config.ACCOUNT_LIMIT,
        )
        db.add(user)
    if config.REGISTRATION_MODE == "admin_approval":
        user.verification_hash = None
        user.verification_expires = None
        user.approved_at = None
        user.rejected_at = None
        db.commit()
        return {
            "ok": True,
            "approval_required": True,
            "message": "Registration saved. Your account needs administrator approval before you can sign in. Please try again tomorrow; access is available once approved.",
        }

    token = secrets.token_urlsafe(32)
    user.verification_hash = _token_hash(token)
    user.verification_expires = utcnow() + VERIFICATION_TTL
    db.commit()
    try:
        send_account_link(
            email,
            "Verify your GB-Pips account",
            _action_link("verify-email", token),
            "verify your email address",
        )
    except EmailDeliveryError as exc:
        logger.error("Verification email delivery failed for %s: %s", email, exc)
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    return {"ok": True, "approval_required": False, "message": "Check your email for a verification link."}


@router.post("/verify")
def verify_email(body: TokenIn, db: Session = Depends(get_db)):
    if config.REGISTRATION_MODE == "admin_approval":
        raise HTTPException(status_code=400, detail="Email verification is disabled; an administrator approves accounts.")
    token_hash = _token_hash(body.token)
    user = db.scalar(select(User).where(User.verification_hash == token_hash))
    if user is None or user.verification_expires is None or user.verification_expires < utcnow():
        raise HTTPException(status_code=400, detail="Verification link is invalid or expired.")
    user.verified_at = utcnow()
    user.verification_hash = None
    user.verification_expires = None
    db.commit()
    return {"ok": True, "message": "Email verified. You can now sign in."}


@router.post("/resend-verification")
def resend_verification(body: ForgotPasswordIn, db: Session = Depends(get_db)):
    if config.REGISTRATION_MODE == "admin_approval":
        return {"ok": True, "message": "Email verification is disabled; ask an administrator to approve your account."}
    email = _email(body.email)
    user = db.scalar(select(User).where(User.email == email))
    if user is None or user.verified_at is not None:
        return {"ok": True, "message": "If that account needs verification, a link has been sent."}
    token = secrets.token_urlsafe(32)
    user.verification_hash = _token_hash(token)
    user.verification_expires = utcnow() + VERIFICATION_TTL
    db.commit()
    try:
        send_account_link(
            email,
            "Verify your GB-Pips account",
            _action_link("verify-email", token),
            "verify your email address",
        )
    except EmailDeliveryError as exc:
        logger.error("Verification email delivery failed for %s: %s", email, exc)
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    return {"ok": True, "message": "If that account needs verification, a link has been sent."}


@router.post("/login")
def login(body: LoginIn, db: Session = Depends(get_db)):
    email = _email(body.email)
    user = db.scalar(select(User).where(User.email == email))
    if user is None or not auth.verify_password(body.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Incorrect email or password.")
    if user.rejected_at is not None:
        raise HTTPException(status_code=403, detail="This account was not approved. Contact the administrator.")
    if user.verified_at is None:
        if config.REGISTRATION_MODE == "admin_approval":
            raise HTTPException(status_code=403, detail="Your account is awaiting administrator approval.")
        raise HTTPException(status_code=403, detail="Verify your email before signing in.")
    token, expires = auth.make_token(user)
    return {"token": token, "expires": expires, "user": _profile(user)}


@router.get("/me")
def me(user: User = Depends(auth.current_user)):
    return _profile(user)


@router.put("/password")
def change_password(body: ChangePasswordIn, user: User = Depends(auth.current_user),
                    db: Session = Depends(get_db)):
    if not auth.verify_password(body.current_password, user.password_hash):
        raise HTTPException(status_code=400, detail="Current password is incorrect.")
    user.password_hash = auth.hash_password(body.new_password)
    db.commit()
    token, expires = auth.make_token(user)
    return {"ok": True, "message": "Password changed.", "token": token, "expires": expires,
            "user": _profile(user)}


@router.post("/forgot-password")
def forgot_password(body: ForgotPasswordIn, db: Session = Depends(get_db)):
    email = _email(body.email)
    user = db.scalar(select(User).where(User.email == email, User.verified_at.is_not(None)))
    if user is not None:
        token = secrets.token_urlsafe(32)
        user.reset_hash = _token_hash(token)
        user.reset_expires = utcnow() + RESET_TTL
        db.commit()
        try:
            send_account_link(
                email,
                "Reset your GB-Pips password",
                _action_link("reset-password", token),
                "reset your password",
            )
        except EmailDeliveryError as exc:
            logger.error("Password-reset email delivery failed for %s: %s", email, exc)
    return {"ok": True, "message": "If a verified account exists, password reset instructions have been sent."}


@router.post("/reset-password")
def reset_password(body: ResetPasswordIn, db: Session = Depends(get_db)):
    token_hash = _token_hash(body.token)
    user = db.scalar(select(User).where(User.reset_hash == token_hash))
    if user is None or user.reset_expires is None or user.reset_expires < utcnow():
        raise HTTPException(status_code=400, detail="Password reset link is invalid or expired.")
    user.password_hash = auth.hash_password(body.password)
    user.reset_hash = None
    user.reset_expires = None
    db.commit()
    return {"ok": True, "message": "Password reset. You can now sign in."}


def _profile(user: User) -> dict:
    return {
        "id": user.id,
        "email": user.email,
        "package": user.package,
        "account_limit": user.account_limit,
        "verified": user.verified_at is not None,
        "is_admin": user.is_admin,
    }
