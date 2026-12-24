"""Recognise MT5 reports, Exness exports and simple trade lists, and turn them into trades.

Two layouts are handled:
  * MT5 "Trade History Report" (xlsx or html): sections Positions / Orders / Deals.
  * A flat table with one trade per row (Exness personal-area export, the sample
    template, most journal spreadsheets). Columns are matched by name, see ALIASES.
"""
from __future__ import annotations

import re
from collections import defaultdict, deque
from dataclasses import dataclass, field


from .reader import SHEET_BREAK, Grid
from .values import is_blank, norm, to_dt, to_float, to_side, to_text, to_ticket


@dataclass
class ParseResult:
    fmt: str
    trades: list[dict] = field(default_factory=list)
    cash: list[dict] = field(default_factory=list)
    account: str | None = None
    skipped: int = 0
    warnings: list[str] = field(default_factory=list)


# canonical field -> accepted header names (normalised with values.norm)
ALIASES: dict[str, list[str]] = {
    "ticket": ["ticket", "position", "positionid", "position_id", "order", "orderid", "deal", "trade", "tradeid", "id", "#", "ticketno", "ticketnumber"],
    "symbol": ["symbol", "instrument", "pair", "market", "asset"],
    "side": ["type", "side", "direction", "action", "ordertype", "buysell"],
    "volume": ["volume", "lots", "lot", "size", "lotsize", "quantity", "qty", "volumelots"],
    "open_time": ["opentime", "openingtime", "openingtimeutc", "opendate", "timeopen", "entrytime", "entrydate", "opentimeutc", "time", "date", "datetime"],
    "close_time": ["closetime", "closingtime", "closingtimeutc", "closedate", "timeclose", "exittime", "exitdate", "closetimeutc"],
    "open_price": ["openprice", "openingprice", "entryprice", "priceopen", "entry", "price"],
    "close_price": ["closeprice", "closingprice", "exitprice", "priceclose", "exit"],
    "sl": ["sl", "stoploss", "stop"],
    "tp": ["tp", "takeprofit", "target"],
    "commission": ["commission", "commissionusd", "comm", "commissions"],
    "swap": ["swap", "swapusd", "swaps", "rollover"],
    "fee": ["fee", "fees", "feeusd"],
    "profit": ["profit", "profitusd", "pl", "pnl", "profitloss", "grossprofit", "grosspl", "result"],
    "net": ["netprofit", "net", "netpl", "netpnl", "netprofitusd"],
    "comment": ["comment", "comments", "remark"],
    "close_reason": ["closereason", "reason"],
    "magic": ["magic", "magicnumber", "expert", "ea"],
    # journal columns (optional)
    "justification": ["justification", "reason for entry", "rationale", "thesis", "whyentered"],
    "setup": ["setup", "strategy", "pattern", "playbook"],
    "tags": ["tags", "tag", "labels"],
    "mistakes": ["mistakes", "mistake", "errors"],
    "rating": ["rating", "grade", "score", "stars"],
    "emotion": ["emotion", "mood", "feeling"],
    "notes": ["notes", "note", "journal", "review", "lessons"],
}
_ALIAS = {k: [norm(a) for a in v] for k, v in ALIASES.items()}
JOURNAL_FIELDS = ("justification", "setup", "tags", "mistakes", "rating", "emotion", "notes")


def _first_text(row: list[object]) -> str:
    for c in row:
        if not is_blank(c):
            return str(c).strip()
    return ""


def _cells(row: list[object]) -> list[str]:
    return [norm(c) for c in row]


# ---------------------------------------------------------------- MT5 report

def _is_mt5_report(grid: Grid) -> bool:
    firsts = {_first_text(r).lower() for r in grid[:2000] if r}
    return "positions" in firsts or "deals" in firsts or any("trade history report" in f for f in firsts)


def _section_rows(grid: Grid, name: str) -> tuple[list[str], list[list[object]]] | None:
    """Return (header, data rows) of an MT5 report section such as 'Positions'."""
    start = None
    for i, r in enumerate(grid):
        cells = [c for c in r if not is_blank(c)]
        if len(cells) == 1 and str(cells[0]).strip().lower() == name.lower():
            start = i
            break
    if start is None or start + 1 >= len(grid):
        return None
    header = _cells(grid[start + 1])
    rows = []
    for r in grid[start + 2:]:
        nonblank = [c for c in r if not is_blank(c)]
        if not nonblank:
            # blank spacer row; sections end at the next title row
            continue
        if len(nonblank) == 1 and str(nonblank[0]).strip().lower() in ("orders", "deals", "positions", "open positions", "working orders", "results", "summary"):
            break
        if str(nonblank[0]).strip().endswith(":"):  # "Balance:" summary rows
            break
        rows.append(r)
    return header, rows


def _col(header: list[str], name: str, nth: int = 0) -> int | None:
    hits = [i for i, h in enumerate(header) if h == name]
    return hits[nth] if len(hits) > nth else None


def _get(row: list[object], idx: int | None) -> object:
    if idx is None or idx >= len(row):
        return None
    return row[idx]


def _mt5_account(grid: Grid) -> str | None:
    for r in grid[:20]:
        texts = [str(c).strip() for c in r if not is_blank(c)]
        for i, t in enumerate(texts):
            if t.lower().startswith("account"):
                rest = t.split(":", 1)[1] if ":" in t and t.split(":", 1)[1].strip() else (texts[i + 1] if i + 1 < len(texts) else "")
                m = re.search(r"\d{4,}", rest)
                if m:
                    return m.group()
    return None


def parse_mt5_report(grid: Grid) -> ParseResult:
    res = ParseResult(fmt="mt5_report", account=_mt5_account(grid))

    pos = _section_rows(grid, "Positions")
    if pos:
        h, rows = pos
        c = {
            "open_time": _col(h, "time", 0), "ticket": _col(h, "position"), "symbol": _col(h, "symbol"),
            "side": _col(h, "type"), "volume": _col(h, "volume"), "open_price": _col(h, "price", 0),
            "sl": _col(h, "sl"), "tp": _col(h, "tp"), "close_time": _col(h, "time", 1),
            "close_price": _col(h, "price", 1), "commission": _col(h, "commission"),
            "swap": _col(h, "swap"), "profit": _col(h, "profit"), "comment": _col(h, "comment"),
        }
        for r in rows:
            t = _trade_from(r, c)
            if t:
                res.trades.append(t)
            else:
                res.skipped += 1

    deals = _section_rows(grid, "Deals")
    if deals:
        h, rows = deals
        c = {
            "time": _col(h, "time"), "deal": _col(h, "deal"), "symbol": _col(h, "symbol"),
            "type": _col(h, "type"), "direction": _col(h, "direction"), "volume": _col(h, "volume"),
            "price": _col(h, "price"), "order": _col(h, "order"), "commission": _col(h, "commission"),
            "fee": _col(h, "fee"), "swap": _col(h, "swap"), "profit": _col(h, "profit"),
            "comment": _col(h, "comment"),
        }
        trade_deals = []
        for r in rows:
            typ = str(_get(r, c["type"]) or "").strip().lower()
            ticket = to_ticket(_get(r, c["deal"]))
            when = to_dt(_get(r, c["time"]))
            if not ticket or not when:
                continue
            if typ in ("balance", "credit", "bonus", "correction", "charge", "deposit", "withdrawal"):
                amount = to_float(_get(r, c["profit"])) or 0.0
                kind = "credit" if typ in ("credit", "bonus") else ("deposit" if amount >= 0 else "withdrawal")
                if typ in ("charge", "correction"):
                    kind = "other"
                res.cash.append({"ticket": ticket, "time": when, "amount": amount, "kind": kind,
                                 "comment": to_text(_get(r, c["comment"]))})
            elif typ in ("buy", "sell"):
                trade_deals.append({
                    "ticket": ticket, "time": when, "symbol": to_text(_get(r, c["symbol"])), "type": typ,
                    "direction": str(_get(r, c["direction"]) or "").strip().lower(),
                    "volume": to_float(_get(r, c["volume"])) or 0.0, "price": to_float(_get(r, c["price"])),
                    "commission": to_float(_get(r, c["commission"])) or 0.0, "fee": to_float(_get(r, c["fee"])) or 0.0,
                    "swap": to_float(_get(r, c["swap"])) or 0.0, "profit": to_float(_get(r, c["profit"])) or 0.0,
                    "comment": to_text(_get(r, c["comment"])),
                })
        if not pos and trade_deals:
            res.trades.extend(_trades_from_deals(trade_deals))
            res.warnings.append("No Positions section found, trades were rebuilt from the Deals section.")

    if not pos and not deals:
        res.warnings.append("This looks like an MT5 report but no Positions or Deals table was found.")
    return res


def _trades_from_deals(deals: list[dict]) -> list[dict]:
    """FIFO-match entry and exit deals per symbol (fallback when Positions is missing)."""
    deals.sort(key=lambda d: d["time"])
    open_q: dict[tuple[str, str], deque] = defaultdict(deque)
    trades = []
    for d in deals:
        if d["direction"] == "in":
            open_q[(d["symbol"], d["type"])].append(d)
            continue
        if d["direction"] not in ("out", "out by", "in/out", "inout"):
            continue
        entry_side = "buy" if d["type"] == "sell" else "sell"
        q = open_q[(d["symbol"], entry_side)]
        entry = q.popleft() if q else None
        trades.append({
            "ticket": f"D{d['ticket']}", "symbol": d["symbol"], "side": entry_side, "volume": d["volume"],
            "open_time": entry["time"] if entry else d["time"], "close_time": d["time"],
            "open_price": entry["price"] if entry else None, "close_price": d["price"],
            "commission": d["commission"] + (entry["commission"] if entry else 0.0),
            "fee": d["fee"] + (entry["fee"] if entry else 0.0), "swap": d["swap"], "profit": d["profit"],
            "comment": d["comment"],
        })
    return trades


def _trade_from(row: list[object], c: dict[str, int | None]) -> dict | None:
    ticket = to_ticket(_get(row, c.get("ticket")))
    symbol = to_text(_get(row, c.get("symbol")))
    side = to_side(_get(row, c.get("side")))
    open_time = to_dt(_get(row, c.get("open_time")))
    close_time = to_dt(_get(row, c.get("close_time")))
    if not open_time and close_time:
        open_time = close_time
    if not ticket or not symbol or not side or not open_time:
        return None
    profit = to_float(_get(row, c.get("profit")))
    commission = to_float(_get(row, c.get("commission"))) or 0.0
    swap = to_float(_get(row, c.get("swap"))) or 0.0
    fee = to_float(_get(row, c.get("fee"))) or 0.0
    net = to_float(_get(row, c.get("net")))
    if profit is None and net is not None:
        profit = net - commission - swap - fee
    t = {
        "ticket": ticket, "symbol": symbol, "side": side,
        "volume": to_float(_get(row, c.get("volume"))) or 0.0,
        "open_time": open_time, "close_time": close_time,
        "open_price": to_float(_get(row, c.get("open_price"))),
        "close_price": to_float(_get(row, c.get("close_price"))),
        "sl": to_float(_get(row, c.get("sl"))) or None, "tp": to_float(_get(row, c.get("tp"))) or None,
        "commission": commission, "swap": swap, "fee": fee, "profit": profit or 0.0,
        "comment": to_text(_get(row, c.get("comment"))),
        "close_reason": to_text(_get(row, c.get("close_reason"))),
        "magic": to_text(_get(row, c.get("magic"))),
    }
    journal = {}
    for f in JOURNAL_FIELDS:
        v = _get(row, c.get(f))
        if not is_blank(v):
            if f == "rating":
                r = to_float(v)
                if r is not None:
                    journal[f] = max(1, min(5, int(round(r))))
            else:
                journal[f] = to_text(v)
    if journal:
        t["journal"] = journal
    return t


# ---------------------------------------------------------------- flat tables

def _match_header(header: list[str]) -> dict[str, int]:
    cols: dict[str, int] = {}
    used: set[int] = set()
    # exact alias matches, in priority order of each alias list
    for fieldname, aliases in _ALIAS.items():
        for a in aliases:
            for i, h in enumerate(header):
                if i not in used and h and h == a:
                    cols[fieldname] = i
                    used.add(i)
                    break
            if fieldname in cols:
                break
    return cols


def _find_header(grid: Grid) -> tuple[int, dict[str, int]] | None:
    best = None
    for i, r in enumerate(grid[:50]):
        cols = _match_header(_cells(r))
        score = len(cols)
        if {"symbol", "side"} <= cols.keys() and ("profit" in cols or "net" in cols) and score >= 4:
            if best is None or score > best[1].__len__():
                best = (i, cols)
    return best


def parse_flat(grid: Grid, fmt: str) -> ParseResult:
    res = ParseResult(fmt=fmt)
    found = _find_header(grid)
    if not found:
        res.warnings.append(
            "Could not find a header row. The file needs columns for at least Ticket, Symbol, Type, "
            "Open time and Profit. See the sample file for the expected layout.")
        return res
    hi, cols = found
    header = _cells(grid[hi])
    if "exness" in " ".join(header) or any(h.endswith("utc") for h in header):
        res.fmt = "exness"
    missing_ticket = "ticket" not in cols
    for r in grid[hi + 1:]:
        if r and r[0] == SHEET_BREAK:
            break
        if not any(not is_blank(c) for c in r):
            continue
        if missing_ticket:
            # build a stable ticket from the row contents so re-uploads still de-duplicate
            r = list(r)
            key = "|".join(str(_get(r, cols.get(k)) or "") for k in ("symbol", "side", "open_time", "volume", "open_price"))
            cols_t = dict(cols, ticket=len(r))
            r.append("R" + _hash(key))
            t = _trade_from(r, cols_t)
        else:
            t = _trade_from(r, cols)
        if t:
            res.trades.append(t)
        else:
            res.skipped += 1
    if missing_ticket:
        res.warnings.append("No ticket column found; a ticket was generated from symbol, side, open time and volume.")
    return res


def _hash(s: str) -> str:
    import hashlib
    return hashlib.sha1(s.encode()).hexdigest()[:12]


def parse_grid(grid: Grid, reader_fmt: str) -> ParseResult:
    if _is_mt5_report(grid):
        return parse_mt5_report(grid)
    return parse_flat(grid, "table_" + reader_fmt)


