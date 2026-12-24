"""Deterministic demo data plus sample Excel files (MT5 report layout and a simple template)."""
from __future__ import annotations

import io
import random
from datetime import datetime, timedelta

from sqlalchemy.orm import Session

SAMPLE_ACCOUNT = "10012345"

# symbol: (start price, pip size, usd per pip per lot, digits, typical lots)
SYMBOLS = {
    "EURUSD": (1.0850, 0.0001, 10.0, 5, (0.2, 1.0)),
    "GBPUSD": (1.2700, 0.0001, 10.0, 5, (0.2, 1.0)),
    "USDJPY": (150.20, 0.01, 6.6, 3, (0.2, 1.0)),
    "XAUUSD": (2350.0, 0.1, 10.0, 2, (0.05, 0.5)),
    "BTCUSD": (68000.0, 1.0, 1.0, 2, (0.05, 0.3)),
    "US30": (39000.0, 1.0, 1.0, 1, (0.5, 3.0)),
}
WEIGHTS = [30, 18, 10, 28, 6, 8]
SETUPS = ["Breakout", "Pullback", "Reversal", "Range", "Trend continuation", "News"]
SETUP_EDGE = {"Breakout": 0.46, "Pullback": 0.52, "Reversal": 0.36, "Range": 0.44, "Trend continuation": 0.50, "News": 0.34}
MISTAKES = ["Moved SL", "Early exit", "Oversized", "FOMO entry", "No plan", "Revenge trade"]
TAGS = ["A+ setup", "Scalp", "Swing", "Counter-trend", "Session open"]
JUSTIFY = {
    "Breakout": "Price broke and closed above the Asian range high with rising volume; entered on the retest.",
    "Pullback": "Clear uptrend on H4, waited for a pullback into the 50 EMA and a bullish engulfing on M15.",
    "Reversal": "Double top at daily resistance with bearish divergence on RSI; small size, counter-trend.",
    "Range": "Faded the range extreme with a tight stop beyond the wick; target mid-range.",
    "Trend continuation": "Higher highs and higher lows on H1; entered on break of the flag with stop under the flag low.",
    "News": "Traded the post-CPI move after the first 5 minute candle closed; wide stop.",
}


def _gen(seed: int = 42):
    rng = random.Random(seed)
    prices = {s: v[0] for s, v in SYMBOLS.items()}
    trades, cash = [], []
    t = datetime(2026, 1, 5, 0, 0)
    end = datetime(2026, 12, 4)
    cash.append({"ticket": "900001", "time": t - timedelta(days=1), "amount": 5000.0, "kind": "deposit", "comment": "Initial deposit"})
    cash.append({"ticket": "900002", "time": datetime(2026, 5, 4, 9), "amount": 2000.0, "kind": "deposit", "comment": "Top up"})
    cash.append({"ticket": "900003", "time": datetime(2026, 9, 1, 9), "amount": -1500.0, "kind": "withdrawal", "comment": "Withdrawal"})
    ticket = 50_000_000
    skill = 0.0
    balance = 5000.0
    while t < end:
        if t.weekday() >= 5:
            t += timedelta(days=1)
            continue
        for _ in range(rng.choice([0, 1, 1, 2, 2, 3])):
            sym = rng.choices(list(SYMBOLS), WEIGHTS)[0]
            base, pip, pipval, digits, (lmin, lmax) = SYMBOLS[sym]
            hour = rng.choices(range(24), [1, 1, 1, 1, 1, 1, 2, 6, 9, 8, 6, 4, 5, 9, 10, 8, 5, 3, 2, 1, 1, 1, 1, 1])[0]
            open_t = t.replace(hour=hour, minute=rng.randrange(60), second=rng.randrange(60))
            setup = rng.choice(SETUPS)
            side = rng.choice(["buy", "sell"])
            stop_pips = rng.uniform(8, 40) * (10 if sym in ("XAUUSD",) else 1) * (40 if sym in ("BTCUSD", "US30") else 1)
            risk = balance * rng.uniform(0.004, 0.012)  # risk 0.4% to 1.2% per trade
            lots = max(0.01, round(risk / (stop_pips * pipval), 2))
            p_win = SETUP_EDGE[setup] + skill + (0.04 if 7 <= hour < 16 else -0.05)
            win = rng.random() < p_win
            rr = rng.uniform(0.5, 2.1) if win else -rng.uniform(0.6, 1.05)
            pips = stop_pips * rr
            dur = timedelta(minutes=rng.choice([rng.uniform(2, 30), rng.uniform(30, 240), rng.uniform(240, 2000)]))
            close_t = (open_t + dur).replace(microsecond=0)
            open_p = prices[sym] * (1 + rng.gauss(0, 0.002))
            prices[sym] = open_p
            move = pips * pip * (1 if side == "buy" else -1)
            close_p = open_p + move
            sl = open_p - stop_pips * pip * (1 if side == "buy" else -1)
            tp = open_p + stop_pips * 2 * pip * (1 if side == "buy" else -1)
            profit = round(pips * pipval * lots, 2)
            commission = round(-7.0 * lots, 2) if sym in ("EURUSD", "GBPUSD", "USDJPY") else 0.0
            swap = round(-rng.uniform(0.2, 3.0) * lots, 2) if dur > timedelta(hours=10) else 0.0
            balance += profit + commission + swap
            ticket += rng.randint(3, 40)
            mistakes = []
            if not win and rng.random() < 0.35:
                mistakes = rng.sample(MISTAKES, k=rng.choice([1, 1, 2]))
            trades.append({
                "ticket": str(ticket), "symbol": sym, "side": side, "volume": lots,
                "open_time": open_t, "close_time": close_t,
                "open_price": round(open_p, digits), "close_price": round(close_p, digits),
                "sl": round(sl, digits), "tp": round(tp, digits),
                "commission": commission, "swap": swap, "fee": 0.0, "profit": profit,
                "comment": ("[tp]" if rr > 1.9 else "[sl]" if rr <= -0.95 else None),
                "journal": None if rng.random() < 0.35 else {
                    "setup": setup,
                    "justification": JUSTIFY[setup],
                    "tags": ", ".join(rng.sample(TAGS, k=rng.choice([0, 1, 2]))) or None,
                    "mistakes": ", ".join(mistakes) or None,
                    "rating": max(1, min(5, (4 if win else 2) + rng.choice([-1, 0, 0, 1]) - len(mistakes))),
                    "followed_plan": not mistakes,
                    "notes": rng.choice([None, None, "Managed well.", "Should have taken partials at 1R.",
                                         "Entry was late, chased the move.", "Textbook execution."]),
                },
            })
        if t.date() == datetime(2026, 5, 4).date():
            balance += 2000
        if t.date() == datetime(2026, 9, 1).date():
            balance -= 1500
        skill = min(0.05, skill + 0.0003)  # trader slowly improves
        t += timedelta(days=1)
    return trades, cash


def load_sample_data(db: Session, owner_id: int) -> dict:
    from .importers.parsers import ParseResult
    from .importers.service import save_parsed
    from .models import ImportBatch

    trades, cash = _gen()
    res = ParseResult(fmt="sample", trades=trades, cash=cash, account=SAMPLE_ACCOUNT)
    stats = save_parsed(db, res, SAMPLE_ACCOUNT, "sample", owner_id)
    db.add(ImportBatch(owner_id=owner_id, filename="built-in sample data", fmt="sample", account=SAMPLE_ACCOUNT,
                       trades_new=stats["trades_new"], trades_updated=stats["trades_updated"],
                       trades_unchanged=stats["trades_unchanged"], cash_new=stats["cash_new"]))
    db.commit()
    return {"ok": True, "account": SAMPLE_ACCOUNT, **stats}


def _fmt_t(d: datetime) -> str:
    return d.strftime("%Y.%m.%d %H:%M:%S")


def mt5_report_xlsx() -> bytes:
    """Same layout as MT5 'Report > Open XML (MS Office Excel 2007)' from the History tab."""
    from openpyxl import Workbook
    from openpyxl.styles import Font

    trades, cash = _gen()
    wb = Workbook()
    ws = wb.active
    ws.title = "Sheet1"
    bold = Font(bold=True)
    ws.append(["Trade History Report"])
    ws.append(["Name:", None, None, "Demo Trader"])
    ws.append(["Account:", None, None, f"{SAMPLE_ACCOUNT} (USD, Demo-Server, demo, Hedge)"])
    ws.append(["Company:", None, None, "Sample Broker"])
    ws.append(["Date:", None, None, "2026.12.05 10:00"])
    ws.append([])
    ws.append(["Positions"])
    ws.cell(ws.max_row, 1).font = bold
    ws.append(["Time", "Position", "Symbol", "Type", "Volume", "Price", "S / L", "T / P", "Time", "Price", "Commission", "Swap", "Profit"])
    for t in trades:
        ws.append([_fmt_t(t["open_time"]), int(t["ticket"]), t["symbol"], t["side"], t["volume"],
                   t["open_price"], t["sl"], t["tp"], _fmt_t(t["close_time"]), t["close_price"],
                   t["commission"], t["swap"], t["profit"]])
    ws.append([])
    ws.append(["Orders"])
    ws.cell(ws.max_row, 1).font = bold
    ws.append(["Open Time", "Order", "Symbol", "Type", "Volume", "Price", "S / L", "T / P", "Time", "State", "Comment"])
    ws.append([])
    ws.append(["Deals"])
    ws.cell(ws.max_row, 1).font = bold
    ws.append(["Time", "Deal", "Symbol", "Type", "Direction", "Volume", "Price", "Order", "Commission", "Fee", "Swap", "Profit", "Balance", "Comment"])
    events = [(c["time"], "cash", c) for c in cash] + [(t["open_time"], "in", t) for t in trades] + [(t["close_time"], "out", t) for t in trades]
    events.sort(key=lambda e: e[0])
    bal = 0.0
    deal = 70_000_000
    for when, kind, x in events:
        deal += 1
        if kind == "cash":
            bal += x["amount"]
            ws.append([_fmt_t(when), int(x["ticket"]), None, "balance", None, None, None, None, 0, 0, 0, x["amount"], round(bal, 2), x["comment"]])
        elif kind == "in":
            ws.append([_fmt_t(when), deal, x["symbol"], x["side"], "in", x["volume"], x["open_price"], int(x["ticket"]),
                       round(x["commission"] / 2, 2), 0, 0, 0, round(bal, 2), None])
        else:
            pnl = x["profit"] + x["commission"] + x["swap"]
            bal += pnl
            ws.append([_fmt_t(when), deal, x["symbol"], "sell" if x["side"] == "buy" else "buy", "out", x["volume"],
                       x["close_price"], int(x["ticket"]) + 1, round(x["commission"] / 2, 2), 0, x["swap"], x["profit"],
                       round(bal, 2), x["comment"]])
    ws.append([])
    ws.append(["Balance:", None, None, round(bal, 2)])
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def template_xlsx() -> bytes:
    """Simple one-row-per-trade layout, with optional journal columns."""
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill

    trades, _ = _gen(seed=7)
    wb = Workbook()
    ws = wb.active
    ws.title = "Trades"
    head = ["Ticket", "Open Time", "Close Time", "Symbol", "Type", "Volume", "Open Price", "Close Price",
            "S/L", "T/P", "Commission", "Swap", "Profit", "Setup", "Tags", "Justification", "Mistakes", "Rating", "Notes"]
    ws.append(head)
    for c in ws[1]:
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = PatternFill("solid", fgColor="1F2937")
    for t in trades[:25]:
        j = t["journal"] or {}
        ws.append([f"T{t['ticket']}", t["open_time"], t["close_time"], t["symbol"], t["side"], t["volume"], t["open_price"],
                   t["close_price"], t["sl"], t["tp"], t["commission"], t["swap"], t["profit"], j.get("setup"),
                   j.get("tags"), j.get("justification"), j.get("mistakes"), j.get("rating"), j.get("notes")])
    for col, w in zip("ABCDEFGHIJKLMNOPQRS", [12, 19, 19, 10, 7, 8, 11, 11, 10, 10, 11, 8, 10, 18, 18, 50, 20, 7, 30]):
        ws.column_dimensions[col].width = w
    for row in ws.iter_rows(min_row=2, min_col=2, max_col=3):
        for c in row:
            c.number_format = "yyyy-mm-dd hh:mm:ss"
    help_ws = wb.create_sheet("How to use")
    for line in [
        ["One row per closed trade. Required columns: Ticket, Open Time, Symbol, Type (buy/sell), Profit."],
        ["Recommended: Close Time, Volume, Open Price, Close Price, Commission, Swap."],
        ["Optional journal columns: Setup, Tags, Justification, Mistakes, Rating (1-5), Notes."],
        ["Tags and Mistakes can hold several values separated by commas."],
        ["Re-uploading is safe: trades are matched by Ticket, so nothing is duplicated."],
        ["Journal columns only fill empty fields; edits made in the app are never overwritten."],
    ]:
        help_ws.append(line)
    help_ws.column_dimensions["A"].width = 100
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
