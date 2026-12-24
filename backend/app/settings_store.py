"""Key/value settings stored in the database (JSON values)."""
from __future__ import annotations

import json

from sqlalchemy.orm import Session

from .models import Setting

DEFAULTS: dict = {
    "title": "GB-Pips Trading Journal",
    "subtitle": "Live trading performance",
    "currency": "USD",
    "starting_balance": 0.0,
    "server_utc_offset": 0.0,   # Exness MT5 servers run on UTC+0
    "display_tz": "UTC",
    "setups": ["Breakout", "Pullback", "Reversal", "Range", "Trend continuation", "News"],
    "mistakes": ["Moved SL", "Early exit", "Oversized", "FOMO entry", "No plan", "Revenge trade", "Ignored news"],
    "tags": ["A+ setup", "Scalp", "Swing", "Counter-trend", "Session open"],
}


def _key(owner_id: int, key: str) -> str:
    return f"user:{owner_id}:{key}"


def get_all(db: Session, owner_id: int) -> dict:
    out = dict(DEFAULTS)
    prefix = f"user:{owner_id}:"
    for s in db.query(Setting).filter(Setting.key.like(f"{prefix}%")).all():
        try:
            out[s.key[len(prefix):]] = json.loads(s.value) if s.value is not None else None
        except json.JSONDecodeError:
            out[s.key[len(prefix):]] = s.value
    return out


def put(db: Session, owner_id: int, values: dict) -> dict:
    for k, v in values.items():
        if k not in DEFAULTS or v is None:
            continue
        key = _key(owner_id, k)
        row = db.get(Setting, key)
        if row is None:
            db.add(Setting(key=key, value=json.dumps(v)))
        else:
            row.value = json.dumps(v)
    db.commit()
    return get_all(db, owner_id)
