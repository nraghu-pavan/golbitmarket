from __future__ import annotations

import base64
import hashlib
import logging

from cryptography.fernet import Fernet
from fastapi import APIRouter, Depends, HTTPException
from metaapi_cloud_sdk import MetaApi
from metaapi_cloud_sdk.clients.error_handler import ApiException
from metaapi_cloud_sdk.clients.timeout_exception import TimeoutException
from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .. import auth, config
from ..db import get_db
from ..models import TradingAccount, User
from ..schemas import TradingAccountIn

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/accounts", tags=["trading accounts"])


def _cipher() -> Fernet:
    key = base64.urlsafe_b64encode(
        hashlib.sha256(("trading-account-password:" + config.SECRET_KEY).encode()).digest()
    )
    return Fernet(key)


def _account_view(account: TradingAccount) -> dict:
    return {
        "id": account.id,
        "account_number": account.account_number,
        "server": account.server,
        "broker_name": account.broker_name,
        "platform": account.platform,
        "currency": account.currency,
        "status": account.status,
        "status_message": account.status_message,
        "created_at": account.created_at.isoformat(timespec="seconds"),
    }


def _require_metaapi() -> MetaApi:
    if not config.METAAPI_TOKEN:
        raise HTTPException(status_code=503, detail="MetaApi is not configured. Set METAAPI_TOKEN.")
    return MetaApi(config.METAAPI_TOKEN)


async def _read_account_information(account: TradingAccount) -> dict | None:
    if not account.metaapi_account_id:
        return None
    api = _require_metaapi()
    connection = None
    try:
        provider_account = await api.metatrader_account_api.get_account(account.metaapi_account_id)
        await provider_account.reload()
        if provider_account.connection_status != "CONNECTED":
            account.status = "connecting" if provider_account.state != "DEPLOYED" else "disconnected"
            account.status_message = "Waiting for MetaApi to connect to the broker."
            return None
        connection = provider_account.get_rpc_connection()
        await connection.connect()
        await connection.wait_synchronized(timeout_in_seconds=12)
        return await connection.get_account_information()
    finally:
        if connection is not None:
            await connection.close()
        api.close()


@router.get("")
def list_accounts(user: User = Depends(auth.current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(TradingAccount).where(
        TradingAccount.owner_id == user.id
    ).order_by(TradingAccount.id))
    return {
        "items": [_account_view(row) for row in rows],
        "account_limit": user.account_limit,
        "remaining": max(0, user.account_limit - db.scalar(
            select(func.count(TradingAccount.id)).where(TradingAccount.owner_id == user.id)
        )),
    }


@router.post("", status_code=201)
async def connect_account(body: TradingAccountIn, user: User = Depends(auth.current_user),
                          db: Session = Depends(get_db)):
    count = db.scalar(select(func.count(TradingAccount.id)).where(TradingAccount.owner_id == user.id)) or 0
    if count >= user.account_limit:
        raise HTTPException(status_code=409, detail=f"Your package allows {user.account_limit} trading accounts.")
    duplicate = db.scalar(select(TradingAccount.id).where(
        TradingAccount.owner_id == user.id,
        TradingAccount.account_number == body.account_number.strip(),
        TradingAccount.server == body.server.strip(),
    ))
    if duplicate is not None:
        raise HTTPException(status_code=409, detail="This trading account is already connected.")
    api = _require_metaapi()

    account = TradingAccount(
        owner_id=user.id,
        account_number=body.account_number.strip(),
        password_ciphertext=_cipher().encrypt(body.investor_password.encode()).decode(),
        server=body.server.strip(),
        broker_name=body.broker_name.strip(),
        platform=body.platform,
        status="connecting",
        status_message="Submitting account to MetaApi.",
    )
    reserved = db.execute(update(User).where(
        User.id == user.id, User.accounts_used < User.account_limit
    ).values(accounts_used=User.accounts_used + 1))
    if reserved.rowcount != 1:
        db.rollback()
        raise HTTPException(status_code=409, detail=f"Your package allows {user.account_limit} trading accounts.")
    db.add(account)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="This trading account is already connected.") from exc
    db.refresh(account)

    try:
        provider_account = await api.metatrader_account_api.create_account({
            "name": f"{account.broker_name} {account.account_number}",
            "type": "cloud",
            "login": account.account_number,
            "password": body.investor_password,
            "server": account.server,
            "platform": account.platform,
            "application": "GB-Pips Trading Journal",
        })
        account.metaapi_account_id = provider_account.id
        account.status = "connecting"
        account.status_message = "MetaApi is connecting to the broker."
        db.commit()
        await provider_account.deploy()
        try:
            await provider_account.wait_connected(timeout_in_seconds=8)
            info = await _read_account_information(account)
            if info:
                account.currency = str(info.get("currency") or "").upper() or None
                account.status = "connected"
                account.status_message = None
        except TimeoutException:
            account.status_message = "Connection is taking longer than expected. Refresh status shortly."
        db.commit()
        return _account_view(account)
    except ApiException as exc:
        db.rollback()
        account = db.get(TradingAccount, account.id)
        if account is not None:
            account.status = "error"
            account.status_message = "MetaApi could not connect. Check the investor password, broker, and server."
            db.commit()
        logger.warning("MetaApi provisioning failed for trading account id=%s", account.id)
        raise HTTPException(status_code=502, detail=account.status_message) from exc
    finally:
        api.close()


@router.post("/{account_id}/refresh")
async def refresh_account(account_id: int, user: User = Depends(auth.current_user),
                          db: Session = Depends(get_db)):
    account = db.scalar(select(TradingAccount).where(
        TradingAccount.id == account_id, TradingAccount.owner_id == user.id
    ))
    if account is None:
        raise HTTPException(status_code=404, detail="Trading account not found.")
    try:
        info = await _read_account_information(account)
        if info:
            account.currency = str(info.get("currency") or "").upper() or account.currency
            account.status = "connected"
            account.status_message = None
        db.commit()
        return _account_view(account)
    except TimeoutException:
        account.status = "connecting"
        account.status_message = "Account synchronization is still in progress. Try again shortly."
        db.commit()
        return _account_view(account)
    except ApiException as exc:
        logger.warning("MetaApi account refresh failed for trading account id=%s", account.id)
        raise HTTPException(status_code=502, detail="MetaApi could not refresh this account.") from exc


@router.delete("/{account_id}")
async def delete_account(account_id: int, user: User = Depends(auth.current_user),
                         db: Session = Depends(get_db)):
    account = db.scalar(select(TradingAccount).where(
        TradingAccount.id == account_id, TradingAccount.owner_id == user.id
    ))
    if account is None:
        raise HTTPException(status_code=404, detail="Trading account not found.")
    if account.metaapi_account_id:
        api = _require_metaapi()
        try:
            provider_account = await api.metatrader_account_api.get_account(account.metaapi_account_id)
            await provider_account.remove()
        except ApiException as exc:
            logger.warning("MetaApi account removal failed for trading account id=%s", account.id)
            raise HTTPException(status_code=502, detail="MetaApi could not remove this account.") from exc
        finally:
            api.close()
    db.delete(account)
    db.execute(update(User).where(
        User.id == user.id, User.accounts_used > 0
    ).values(accounts_used=User.accounts_used - 1))
    db.commit()
    return {"ok": True}
