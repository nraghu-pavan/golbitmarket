"""Authenticated customer-scoped dashboard endpoints."""
from __future__ import annotations

import csv
import io
from datetime import date, datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response, StreamingResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import analytics, config, settings_store
from ..auth import current_user
from ..db import get_db
from ..models import CashFlow, ImportBatch, JournalEntry, Trade, TradingAccount, User
from ..serialize import cash_dict, trade_dict

router = APIRouter(prefix="/api", tags=["public"])

PUBLIC_SETTING_KEYS = ("title", "subtitle", "currency", "display_tz", "server_utc_offset",
                       "starting_balance", "setups", "mistakes", "tags")


def _data_version(db: Session, owner_id: int) -> str:
    parts = [
        db.scalar(select(func.max(Trade.updated_at)).where(Trade.owner_id == owner_id)),
        db.scalar(select(func.max(JournalEntry.updated_at)).join(Trade).where(Trade.owner_id == owner_id)),
        db.scalar(select(func.max(CashFlow.updated_at)).where(CashFlow.owner_id == owner_id)),
    ]
    count = db.scalar(select(func.count(Trade.id)).where(Trade.owner_id == owner_id)) or 0
    latest = max([p for p in parts if p] or [datetime(2000, 1, 1)])
    return f"{latest.isoformat(timespec='microseconds')}#{count}"


@router.get("/health")
def health():
    return {"ok": True}


@router.get("/meta")
def meta(user: User = Depends(current_user), db: Session = Depends(get_db)):
    s = settings_store.get_all(db, user.id)
    last = db.scalars(select(ImportBatch).where(ImportBatch.owner_id == user.id)
                      .order_by(ImportBatch.id.desc()).limit(1)).first()
    accounts = set(db.scalars(select(Trade.account).where(Trade.owner_id == user.id).distinct()))
    connected = list(db.scalars(select(TradingAccount).where(TradingAccount.owner_id == user.id)))
    accounts.update(account.account_number for account in connected)
    account_currencies = {account.account_number: account.currency for account in connected if account.currency}
    symbols = sorted(db.scalars(select(Trade.symbol).where(Trade.owner_id == user.id).distinct()))
    return {
        "data_version": _data_version(db, user.id),
        "trade_count": db.scalar(select(func.count(Trade.id)).where(Trade.owner_id == user.id)) or 0,
        "accounts": sorted(accounts),
        "account_currencies": account_currencies,
        "symbols": symbols,
        "last_import": last.created_at.isoformat(timespec="seconds") if last else None,
        "public_read": False,
        "is_admin": True,
        "is_operator": user.is_admin,
        "approval_mode": config.REGISTRATION_MODE == "admin_approval",
        "user": {
            "id": user.id,
            "email": user.email,
            "package": user.package,
            "account_limit": user.account_limit,
            "verified": True,
            "is_admin": user.is_admin,
        },
        "settings": {k: s.get(k) for k in PUBLIC_SETTING_KEYS},
        "server_time": _now_iso(),
    }


def _now_iso() -> str:
    from ..models import utcnow
    return utcnow().isoformat(timespec="microseconds")


def _trade_query(owner_id: int, account: str | None, symbol: str | None):
    q = select(Trade).where(Trade.owner_id == owner_id)
    if account:
        q = q.where(Trade.account == account)
    if symbol:
        q = q.where(Trade.symbol == symbol)
    return q


@router.get("/stats")
def stats(account: str | None = None, symbol: str | None = None,
          date_from: date | None = Query(default=None, alias="from"),
          date_to: date | None = Query(default=None, alias="to"),
          user: User = Depends(current_user), db: Session = Depends(get_db)):
    s = settings_store.get_all(db, user.id)
    trades = list(db.scalars(_trade_query(user.id, account, None)))
    cq = select(CashFlow).where(CashFlow.owner_id == user.id)
    if account:
        cq = cq.where(CashFlow.account == account)
    cash = list(db.scalars(cq))
    ctx = analytics.Ctx(float(s.get("server_utc_offset") or 0), s.get("display_tz") or "UTC")
    out = analytics.compute(trades, cash, starting_balance=float(s.get("starting_balance") or 0),
                            ctx=ctx, symbol=symbol, date_from=date_from, date_to=date_to)
    out["data_version"] = _data_version(db, user.id)
    if account:
        linked = db.scalar(select(TradingAccount).where(
            TradingAccount.owner_id == user.id, TradingAccount.account_number == account
        ))
        currency = linked.currency if linked else None
    else:
        connected = list(db.scalars(select(TradingAccount).where(TradingAccount.owner_id == user.id)))
        currency = connected[0].currency if len(connected) == 1 else None
    out["currency"] = currency or s.get("currency")
    return out


@router.get("/trades")
def list_trades(account: str | None = None, symbol: str | None = None,
                since: datetime | None = Query(default=None, description="Only trades changed after this time (incremental refresh)"),
                user: User = Depends(current_user), db: Session = Depends(get_db)):
    q = _trade_query(user.id, account, symbol)
    if since is not None:
        q = q.where(Trade.updated_at > since.replace(tzinfo=None))
    q = q.order_by(Trade.open_time.desc())
    items = [trade_dict(t) for t in db.scalars(q)]
    return {"items": items, "server_time": _now_iso(), "data_version": _data_version(db, user.id),
            "total": db.scalar(select(func.count(Trade.id)).where(Trade.owner_id == user.id)) or 0,
            "incremental": since is not None}


@router.get("/trades/export.csv")
def export_csv(user: User = Depends(current_user), db: Session = Depends(get_db)):
    buf = io.StringIO()
    w = csv.writer(buf)
    cols = ["ticket", "account", "symbol", "side", "volume", "open_time", "close_time", "open_price",
            "close_price", "sl", "tp", "commission", "swap", "fee", "profit", "net",
            "setup", "tags", "mistakes", "rating", "justification", "notes"]
    w.writerow(cols)
    for t in db.scalars(select(Trade).where(Trade.owner_id == user.id).order_by(Trade.open_time)):
        d = trade_dict(t)
        j = d["journal"] or {}
        w.writerow([d["ticket"], d["account"], d["symbol"], d["side"], d["volume"], d["open_time"], d["close_time"],
                    d["open_price"], d["close_price"], d["sl"], d["tp"], d["commission"], d["swap"], d["fee"],
                    d["profit"], d["net"], j.get("setup"), ", ".join(j.get("tags") or []),
                    ", ".join(j.get("mistakes") or []), j.get("rating"), j.get("justification"), j.get("notes")])
    return StreamingResponse(iter([buf.getvalue()]), media_type="text/csv",
                             headers={"Content-Disposition": "attachment; filename=trades.csv"})


@router.get("/trades/{trade_id}")
def get_trade(trade_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    t = db.scalar(select(Trade).where(Trade.id == trade_id, Trade.owner_id == user.id))
    if not t:
        raise HTTPException(404, "Trade not found")
    return trade_dict(t)


@router.get("/cash")
def list_cash(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return [cash_dict(c) for c in db.scalars(
        select(CashFlow).where(CashFlow.owner_id == user.id).order_by(CashFlow.time)
    )]


@router.get("/sample/{kind}")
def sample_file(kind: str):
    from ..sample import mt5_report_xlsx, template_xlsx
    if kind == "template.xlsx":
        data = template_xlsx()
    elif kind == "mt5-report.xlsx":
        data = mt5_report_xlsx()
    else:
        raise HTTPException(404, "Unknown sample")
    return Response(data, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": f"attachment; filename=sample-{kind}"})
