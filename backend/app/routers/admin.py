"""Authenticated customer data management endpoints."""
from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from .. import auth, config, settings_store
from ..db import get_db
from ..importers.reader import UnsupportedFile
from ..importers.service import import_file
from ..models import CashFlow, ImportBatch, JournalEntry, SyncState, Trade, User, utcnow
from ..schemas import JournalIn, SettingsIn, TradeIn
from ..sample import SAMPLE_ACCOUNT
from ..serialize import trade_dict

router = APIRouter(prefix="/api", tags=["admin"])


# -------------------------------------------------------------- user review

def _require_approval_mode() -> None:
    if config.REGISTRATION_MODE != "admin_approval":
        raise HTTPException(409, "Account approvals are disabled.")


@router.get("/admin/users/pending")
def pending_users(user: User = Depends(auth.require_operator), db: Session = Depends(get_db)):
    _require_approval_mode()
    rows = db.scalars(
        select(User).where(
            User.approved_at.is_(None),
            User.rejected_at.is_(None),
            User.verified_at.is_(None),
            User.is_admin.is_(False),
        ).order_by(User.created_at)
    )
    return [{
        "id": item.id,
        "email": item.email,
        "created_at": item.created_at.isoformat(timespec="seconds"),
    } for item in rows]


@router.post("/admin/users/{user_id}/approve")
def approve_user(user_id: int, user: User = Depends(auth.require_operator), db: Session = Depends(get_db)):
    _require_approval_mode()
    target = db.get(User, user_id)
    if target is None:
        raise HTTPException(404, "User not found.")
    if target.is_admin or target.rejected_at is not None or target.verified_at is not None:
        raise HTTPException(409, "This account cannot be approved.")
    target.approved_at = utcnow()
    target.verified_at = target.approved_at
    target.verification_hash = None
    target.verification_expires = None
    db.commit()
    return {"ok": True, "message": "Account approved."}


@router.post("/admin/users/{user_id}/reject")
def reject_user(user_id: int, user: User = Depends(auth.require_operator), db: Session = Depends(get_db)):
    _require_approval_mode()
    target = db.get(User, user_id)
    if target is None:
        raise HTTPException(404, "User not found.")
    if target.is_admin or target.approved_at is not None or target.verified_at is not None:
        raise HTTPException(409, "This account cannot be rejected.")
    target.rejected_at = utcnow()
    target.verification_hash = None
    target.verification_expires = None
    db.commit()
    return {"ok": True, "message": "Account rejected."}


# ------------------------------------------------------------------ import

@router.post("/import")
async def upload(file: UploadFile = File(...), account: str | None = Form(default=None),
                 user: User = Depends(auth.current_user), db: Session = Depends(get_db)):
    data = await file.read()
    if len(data) > config.MAX_UPLOAD_MB * 1024 * 1024:
        raise HTTPException(413, f"File is larger than {config.MAX_UPLOAD_MB:g} MB. Split it by date range.")
    if not data:
        raise HTTPException(400, "The file is empty.")
    try:
        return import_file(db, file.filename or "upload", data, account, user.id)
    except UnsupportedFile as e:
        raise HTTPException(400, str(e))
    except Exception as e:  # show a readable message instead of a 500
        db.rollback()
        raise HTTPException(400, f"Could not read this file: {e}")


@router.get("/import/history")
def import_history(user: User = Depends(auth.current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(ImportBatch).where(ImportBatch.owner_id == user.id).order_by(ImportBatch.id.desc()).limit(50))
    return [{"id": b.id, "filename": b.filename, "format": b.fmt, "account": b.account,
             "trades_new": b.trades_new, "trades_updated": b.trades_updated,
             "trades_unchanged": b.trades_unchanged, "cash_new": b.cash_new,
             "rows_skipped": b.rows_skipped, "message": b.message,
             "created_at": b.created_at.isoformat(timespec="seconds")} for b in rows]


# ------------------------------------------------------------------ trades & journal

def _apply_journal(t: Trade, j: JournalIn) -> None:
    data = j.model_dump()
    for k in ("tags", "mistakes"):
        v = data.get(k)
        if isinstance(v, list):
            data[k] = ", ".join(x.strip() for x in v if x and x.strip()) or None
    for k in ("justification", "setup", "emotion", "notes", "screenshot_url"):
        if isinstance(data.get(k), str) and not data[k].strip():
            data[k] = None
    if t.journal is None:
        t.journal = JournalEntry(**data)
    else:
        for k, v in data.items():
            setattr(t.journal, k, v)
    t.updated_at = utcnow()  # so incremental refresh picks it up


@router.put("/trades/{trade_id}/journal")
def save_journal(trade_id: int, body: JournalIn, user: User = Depends(auth.current_user),
                 db: Session = Depends(get_db)):
    t = db.scalar(select(Trade).where(Trade.id == trade_id, Trade.owner_id == user.id))
    if not t:
        raise HTTPException(404, "Trade not found")
    _apply_journal(t, body)
    db.commit()
    db.refresh(t)
    return trade_dict(t)


@router.post("/trades")
def add_trade(body: TradeIn, user: User = Depends(auth.current_user), db: Session = Depends(get_db)):
    account = body.account or "default"
    ticket = body.ticket or f"M{uuid.uuid4().hex[:10]}"
    if db.scalar(select(Trade).where(Trade.owner_id == user.id, Trade.account == account, Trade.ticket == ticket)):
        raise HTTPException(409, f"Ticket {ticket} already exists")
    fields = body.model_dump(exclude={"journal", "ticket", "account"})
    fields["symbol"] = fields["symbol"].strip()
    fields["open_time"] = fields["open_time"].replace(tzinfo=None)
    if fields.get("close_time"):
        fields["close_time"] = fields["close_time"].replace(tzinfo=None)
    t = Trade(owner_id=user.id, account=account, ticket=ticket, source="manual", **fields)
    db.add(t)
    if body.journal:
        _apply_journal(t, body.journal)
    db.commit()
    db.refresh(t)
    return trade_dict(t)


@router.put("/trades/{trade_id}")
def edit_trade(trade_id: int, body: TradeIn, user: User = Depends(auth.current_user),
               db: Session = Depends(get_db)):
    t = db.scalar(select(Trade).where(Trade.id == trade_id, Trade.owner_id == user.id))
    if not t:
        raise HTTPException(404, "Trade not found")
    fields = body.model_dump(exclude={"journal", "ticket", "account"})
    for k, v in fields.items():
        if hasattr(v, "tzinfo"):
            v = v.replace(tzinfo=None)
        setattr(t, k, v.strip() if k == "symbol" else v)
    if body.journal:
        _apply_journal(t, body.journal)
    db.commit()
    db.refresh(t)
    return trade_dict(t)


@router.delete("/trades/{trade_id}")
def delete_trade(trade_id: int, user: User = Depends(auth.current_user), db: Session = Depends(get_db)):
    t = db.scalar(select(Trade).where(Trade.id == trade_id, Trade.owner_id == user.id))
    if not t:
        raise HTTPException(404, "Trade not found")
    db.delete(t)
    db.commit()
    return {"ok": True}


# ------------------------------------------------------------------ settings & data

@router.get("/settings")
def get_settings(user: User = Depends(auth.current_user), db: Session = Depends(get_db)):
    return settings_store.get_all(db, user.id)


@router.put("/settings")
def put_settings(body: SettingsIn, user: User = Depends(auth.current_user), db: Session = Depends(get_db)):
    vals = body.model_dump(exclude_none=True)
    if "display_tz" in vals:
        from zoneinfo import ZoneInfo
        try:
            ZoneInfo(vals["display_tz"])
        except Exception:
            raise HTTPException(400, f"Unknown time zone {vals['display_tz']!r}. Use a name like Asia/Kolkata or Europe/London.")
    s = settings_store.put(db, user.id, vals)
    # bump data version so open dashboards refresh
    t = db.scalars(select(Trade).where(Trade.owner_id == user.id).limit(1)).first()
    if t:
        t.updated_at = utcnow()
        db.commit()
    return s


@router.post("/sample/load")
def load_sample(user: User = Depends(auth.current_user), db: Session = Depends(get_db)):
    from ..sample import load_sample_data
    return load_sample_data(db, user.id)


@router.delete("/data")
def wipe(confirm: str, scope: str = "all", user: User = Depends(auth.current_user),
         db: Session = Depends(get_db)):
    """scope=all wipes everything; scope=sample removes only the demo account."""
    if confirm != "DELETE":
        raise HTTPException(400, "Pass confirm=DELETE")
    if scope == "sample":
        own_sample_ids = select(Trade.id).where(Trade.owner_id == user.id, Trade.account == SAMPLE_ACCOUNT)
        db.execute(delete(JournalEntry).where(JournalEntry.trade_id.in_(own_sample_ids)))
        db.execute(delete(Trade).where(Trade.owner_id == user.id, Trade.account == SAMPLE_ACCOUNT))
        db.execute(delete(CashFlow).where(CashFlow.owner_id == user.id, CashFlow.account == SAMPLE_ACCOUNT))
    else:
        own_trade_ids = select(Trade.id).where(Trade.owner_id == user.id)
        db.execute(delete(JournalEntry).where(JournalEntry.trade_id.in_(own_trade_ids)))
        db.execute(delete(Trade).where(Trade.owner_id == user.id))
        db.execute(delete(CashFlow).where(CashFlow.owner_id == user.id))
        db.execute(delete(ImportBatch).where(ImportBatch.owner_id == user.id))
        db.execute(delete(SyncState).where(SyncState.owner_id == user.id))
    db.commit()
    return {"ok": True}
