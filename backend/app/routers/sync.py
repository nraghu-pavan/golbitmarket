"""Hooks for live Exness sync (next phase).

Design: a sync source keeps a checkpoint in sync_state. The first run pulls the
whole history once (full_done=False), later runs only ask for deals after
last_deal_time. Two sources are planned:
  * "agent"   - a small script on the Windows VPS reads MT5 and POSTs to /api/sync/agent/push
  * "metaapi" - the server pulls from MetaApi with the investor password
The push endpoint below already works so the VPS agent can be added without API changes.
"""
from __future__ import annotations

import os

from fastapi import APIRouter, Depends, Header, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import config
from ..auth import require_admin
from ..db import get_db
from ..importers.parsers import ParseResult
from ..importers.service import save_parsed
from ..importers.values import to_dt, to_float, to_side, to_text, to_ticket
from ..models import ImportBatch, SyncState, TradingAccount, User, utcnow
from ..schemas import AgentPayload

router = APIRouter(prefix="/api/sync", tags=["sync"])


def _state_dict(s: SyncState) -> dict:
    return {"source": s.source, "account": s.account, "full_done": s.full_done,
            "last_deal_time": s.last_deal_time.isoformat() if s.last_deal_time else None,
            "status": s.status, "updated_at": s.updated_at.isoformat(timespec="seconds")}


@router.get("/status")
def status(user: User = Depends(require_admin), db: Session = Depends(get_db)):
    return {"agent_enabled": bool(os.getenv("AGENT_TOKEN")),
            "metaapi_enabled": bool(config.METAAPI_TOKEN),
            "sources": [_state_dict(s) for s in db.scalars(
                select(SyncState).where(SyncState.owner_id == user.id)
            )]}


@router.post("/run")
def run(user: User = Depends(require_admin)):
    raise HTTPException(501, "Live Exness sync arrives in the next phase. Use Excel import for now.")


@router.post("/agent/push")
def agent_push(body: AgentPayload, authorization: str | None = Header(default=None),
               db: Session = Depends(get_db)):
    token = os.getenv("AGENT_TOKEN")
    if not token:
        raise HTTPException(404, "Agent sync is not enabled (set AGENT_TOKEN).")
    if authorization != f"Bearer {token}":
        raise HTTPException(401, "Bad agent token")
    linked_accounts = list(db.scalars(select(TradingAccount).where(
        TradingAccount.account_number == body.account
    )))
    if not linked_accounts:
        raise HTTPException(404, "No connected customer account matches this account number.")
    if len(linked_accounts) > 1:
        raise HTTPException(409, "Account number is shared across customers; use a customer-specific agent token.")
    owner_id = linked_accounts[0].owner_id
    res = ParseResult(fmt="agent")
    for t in body.trades:
        tr = {
            "ticket": to_ticket(t.get("ticket")), "symbol": to_text(t.get("symbol")) or "",
            "side": to_side(t.get("side")), "volume": to_float(t.get("volume")) or 0.0,
            "open_time": to_dt(t.get("open_time")), "close_time": to_dt(t.get("close_time")),
            "open_price": to_float(t.get("open_price")), "close_price": to_float(t.get("close_price")),
            "sl": to_float(t.get("sl")), "tp": to_float(t.get("tp")),
            "commission": to_float(t.get("commission")) or 0.0, "swap": to_float(t.get("swap")) or 0.0,
            "fee": to_float(t.get("fee")) or 0.0, "profit": to_float(t.get("profit")) or 0.0,
            "comment": to_text(t.get("comment")), "close_reason": to_text(t.get("close_reason")),
            "magic": to_text(t.get("magic")),
        }
        if tr["ticket"] and tr["symbol"] and tr["side"] and tr["open_time"]:
            res.trades.append(tr)
        else:
            res.skipped += 1
    for c in body.cash:
        when, amt = to_dt(c.get("time")), to_float(c.get("amount"))
        if c.get("ticket") and when and amt is not None:
            res.cash.append({"ticket": str(c["ticket"]), "time": when, "amount": amt,
                             "kind": c.get("kind") or ("deposit" if amt >= 0 else "withdrawal"),
                             "comment": to_text(c.get("comment"))})
    stats = save_parsed(db, res, body.account, "agent", owner_id)
    source_key = f"{owner_id}:agent"
    st = db.get(SyncState, source_key) or SyncState(source=source_key, account=body.account, owner_id=owner_id)
    st.full_done = st.full_done or body.full
    if body.checkpoint_time:
        st.last_deal_time = body.checkpoint_time.replace(tzinfo=None)
    st.status = f"ok: {stats['trades_new']} new, {stats['trades_updated']} updated"
    st.updated_at = utcnow()
    db.add(st)
    db.add(ImportBatch(owner_id=owner_id, filename="vps-agent", fmt="agent", account=body.account, rows_skipped=res.skipped,
                       trades_new=stats["trades_new"], trades_updated=stats["trades_updated"],
                       trades_unchanged=stats["trades_unchanged"], cash_new=stats["cash_new"]))
    db.commit()
    return {"ok": True, **stats, "checkpoint": _state_dict(st)}


@router.get("/agent/checkpoint")
def agent_checkpoint(account: str, authorization: str | None = Header(default=None),
                     db: Session = Depends(get_db)):
    token = os.getenv("AGENT_TOKEN")
    if not token or authorization != f"Bearer {token}":
        raise HTTPException(401, "Bad agent token")
    trading_account = db.scalar(select(TradingAccount).where(TradingAccount.account_number == account))
    if trading_account is None:
        raise HTTPException(404, "No connected customer account matches this account number.")
    st = db.get(SyncState, f"{trading_account.owner_id}:agent")
    return _state_dict(st) if st else {"source": "agent", "full_done": False, "last_deal_time": None}
