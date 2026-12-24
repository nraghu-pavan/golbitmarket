from __future__ import annotations

from .models import CashFlow, Trade


def _iso(d):
    return d.isoformat(timespec="seconds") if d else None


def journal_dict(j) -> dict | None:
    if j is None:
        return None
    split = lambda s: [p.strip() for p in (s or "").split(",") if p.strip()]  # noqa: E731
    return {
        "justification": j.justification, "setup": j.setup, "tags": split(j.tags),
        "mistakes": split(j.mistakes), "rating": j.rating, "emotion": j.emotion,
        "followed_plan": j.followed_plan, "notes": j.notes, "screenshot_url": j.screenshot_url,
        "updated_at": _iso(j.updated_at),
    }


def trade_dict(t: Trade) -> dict:
    dur = (t.close_time - t.open_time).total_seconds() / 60 if t.close_time and t.open_time else None
    upd = t.updated_at
    if t.journal is not None and t.journal.updated_at and (upd is None or t.journal.updated_at > upd):
        upd = t.journal.updated_at
    return {
        "id": t.id, "account": t.account, "ticket": t.ticket, "symbol": t.symbol, "side": t.side,
        "volume": t.volume, "open_time": _iso(t.open_time), "close_time": _iso(t.close_time),
        "open_price": t.open_price, "close_price": t.close_price, "sl": t.sl, "tp": t.tp,
        "commission": t.commission, "swap": t.swap, "fee": t.fee, "profit": t.profit, "net": t.net,
        "comment": t.comment, "close_reason": t.close_reason, "source": t.source,
        "duration_min": round(dur, 1) if dur is not None else None,
        "status": "closed" if t.close_time else "open",
        "updated_at": _iso(upd), "journal": journal_dict(t.journal),
    }


def cash_dict(c: CashFlow) -> dict:
    return {"id": c.id, "account": c.account, "ticket": c.ticket, "time": _iso(c.time),
            "amount": c.amount, "kind": c.kind, "comment": c.comment}
