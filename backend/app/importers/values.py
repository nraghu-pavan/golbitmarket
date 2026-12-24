"""Lenient parsing of numbers, dates and trade sides from spreadsheet cells."""
from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone

_DT_FORMATS = (
    "%Y.%m.%d %H:%M:%S", "%Y.%m.%d %H:%M", "%Y.%m.%d",
    "%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d",
    "%Y/%m/%d %H:%M:%S", "%Y/%m/%d %H:%M", "%Y/%m/%d",
    "%d.%m.%Y %H:%M:%S", "%d.%m.%Y %H:%M", "%d.%m.%Y",
    "%d/%m/%Y %H:%M:%S", "%d/%m/%Y %H:%M", "%d/%m/%Y",
    "%m/%d/%Y %H:%M:%S", "%m/%d/%Y %H:%M", "%m/%d/%Y",
    "%d-%m-%Y %H:%M:%S", "%d-%m-%Y %H:%M", "%d-%m-%Y",
)


def norm(s: object) -> str:
    """Header normaliser: 'S / L' -> 'sl', 'opening_time_utc' -> 'openingtimeutc'."""
    return re.sub(r"[^a-z0-9]", "", str(s or "").lower())


def is_blank(v: object) -> bool:
    return v is None or (isinstance(v, str) and not v.strip())


def to_float(v: object) -> float | None:
    if v is None:
        return None
    if isinstance(v, bool):
        return float(v)
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v).strip().replace(" ", "").replace(" ", "").replace("$", "")
    if not s or s in ("-", "—"):
        return None
    if s.startswith("(") and s.endswith(")"):
        s = "-" + s[1:-1]
    if "," in s and "." in s:
        s = s.replace(",", "")
    elif "," in s:
        s = s.replace(",", ".") if re.fullmatch(r"-?\d+,\d{1,2}", s) else s.replace(",", "")
    s = s.split("/")[0]  # MT5 volume "0.10 / 0.10"
    try:
        return float(s)
    except ValueError:
        m = re.search(r"-?\d+(\.\d+)?", s)
        return float(m.group()) if m else None


def to_dt(v: object) -> datetime | None:
    if v is None:
        return None
    if isinstance(v, datetime):
        if v.tzinfo is not None:
            v = v.astimezone(timezone.utc)
        return v.replace(tzinfo=None)
    if isinstance(v, (int, float)):
        f = float(v)
        if 20000 < f < 80000:  # Excel serial date
            return datetime(1899, 12, 30) + timedelta(days=f)
        if f > 10**11:  # epoch ms
            return datetime(1970, 1, 1) + timedelta(milliseconds=f)
        if f > 10**8:  # epoch seconds
            return datetime(1970, 1, 1) + timedelta(seconds=f)
        return None
    s = str(v).strip()
    if not s:
        return None
    iso = s.replace("Z", "+00:00")
    try:
        d = datetime.fromisoformat(iso)
        if d.tzinfo is not None:
            d = d.astimezone(timezone.utc)
        return d.replace(tzinfo=None)
    except ValueError:
        pass
    s2 = re.sub(r"\.\d+$", "", s)  # drop fractional seconds
    for fmt in _DT_FORMATS:
        try:
            return datetime.strptime(s2, fmt)
        except ValueError:
            continue
    return None


def to_side(v: object) -> str | None:
    s = str(v or "").strip().lower()
    if not s:
        return None
    if s in ("0",) or s.startswith("buy") or s == "long" or s == "b":
        return "buy"
    if s in ("1",) or s.startswith("sell") or s == "short" or s == "s":
        return "sell"
    return None


def to_text(v: object) -> str | None:
    if is_blank(v):
        return None
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    return str(v).strip()


def to_ticket(v: object) -> str | None:
    t = to_text(v)
    if t is None:
        return None
    t = t.lstrip("#").strip()
    return t or None
