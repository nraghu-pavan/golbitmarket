"""Save parsed trades. Upsert by (account, ticket) so uploading the same file twice changes nothing."""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import CashFlow, ImportBatch, JournalEntry, Trade
from .parsers import ParseResult, parse_grid
from .reader import read_any

TRADE_FIELDS = ("symbol", "side", "volume", "open_time", "close_time", "open_price", "close_price",
                "sl", "tp", "commission", "swap", "fee", "profit", "comment", "close_reason", "magic")


def _same(a, b) -> bool:
    if isinstance(a, float) or isinstance(b, float):
        if a is None or b is None:
            return a is None and b is None
        return abs(float(a) - float(b)) < 1e-9
    return a == b


def save_parsed(db: Session, res: ParseResult, account: str, source: str, owner_id: int) -> dict:
    stats = {"trades_new": 0, "trades_updated": 0, "trades_unchanged": 0, "cash_new": 0, "journal_rows": 0}

    tickets = [t["ticket"] for t in res.trades]
    existing: dict[str, Trade] = {}
    for i in range(0, len(tickets), 500):
        chunk = tickets[i:i + 500]
        for tr in db.scalars(select(Trade).where(
            Trade.owner_id == owner_id, Trade.account == account, Trade.ticket.in_(chunk)
        )):
            existing[tr.ticket] = tr

    seen: set[str] = set()
    for t in res.trades:
        if t["ticket"] in seen:
            continue
        seen.add(t["ticket"])
        journal = t.pop("journal", None)
        tr = existing.get(t["ticket"])
        if tr is None:
            tr = Trade(owner_id=owner_id, account=account, ticket=t["ticket"], source=source,
                       **{k: t.get(k) for k in TRADE_FIELDS})
            db.add(tr)
            stats["trades_new"] += 1
        else:
            changed = False
            for k in TRADE_FIELDS:
                v = t.get(k)
                if v is None and k in ("comment", "close_reason", "magic", "sl", "tp"):
                    continue  # never blank out data we already have
                if not _same(getattr(tr, k), v):
                    setattr(tr, k, v)
                    changed = True
            stats["trades_updated" if changed else "trades_unchanged"] += 1
        if journal:
            if tr.journal is None:
                tr.journal = JournalEntry(**journal)
            else:
                for k, v in journal.items():
                    if getattr(tr.journal, k) in (None, ""):
                        setattr(tr.journal, k, v)
            stats["journal_rows"] += 1

    cash_tickets = {c["ticket"] for c in res.cash}
    have_cash = set()
    if cash_tickets:
        have_cash = set(db.scalars(select(CashFlow.ticket).where(
            CashFlow.owner_id == owner_id, CashFlow.account == account, CashFlow.ticket.in_(list(cash_tickets)))))
    for c in res.cash:
        if c["ticket"] in have_cash:
            continue
        have_cash.add(c["ticket"])
        db.add(CashFlow(owner_id=owner_id, account=account, source=source, **c))
        stats["cash_new"] += 1
    return stats


def import_file(db: Session, filename: str, data: bytes, account: str | None, owner_id: int) -> dict:
    reader_fmt, grid = read_any(filename, data)
    res = parse_grid(grid, reader_fmt)
    acct = (account or "").strip() or res.account or "default"
    if not res.trades and not res.cash:
        msg = " ".join(res.warnings) or "No trades were found in this file."
        batch = ImportBatch(owner_id=owner_id, filename=filename, fmt=res.fmt, account=acct,
                            rows_skipped=res.skipped, message=msg)
        db.add(batch)
        db.commit()
        return {"ok": False, "format": res.fmt, "account": acct, "message": msg, "rows_skipped": res.skipped,
                "trades_new": 0, "trades_updated": 0, "trades_unchanged": 0, "cash_new": 0, "warnings": res.warnings}
    stats = save_parsed(db, res, acct, res.fmt, owner_id)
    batch = ImportBatch(owner_id=owner_id, filename=filename, fmt=res.fmt, account=acct, rows_skipped=res.skipped,
                        trades_new=stats["trades_new"], trades_updated=stats["trades_updated"],
                        trades_unchanged=stats["trades_unchanged"], cash_new=stats["cash_new"],
                        message="; ".join(res.warnings) or None)
    db.add(batch)
    db.commit()
    return {"ok": True, "format": res.fmt, "account": acct, "rows_skipped": res.skipped,
            "warnings": res.warnings, "batch_id": batch.id, **stats}
