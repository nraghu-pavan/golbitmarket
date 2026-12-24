"""Trading statistics, pure Python (no pandas) so it stays light on Vercel."""
from __future__ import annotations

import math
from collections import defaultdict
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
# Market sessions by UTC hour of entry.
SESSIONS = [("Asia", 0, 7), ("London", 7, 12), ("London/NY overlap", 12, 16), ("New York", 16, 21), ("Late", 21, 24)]
DURATION_BUCKETS = [("< 5 min", 5), ("5-30 min", 30), ("30 min-2 h", 120), ("2-8 h", 480), ("8-24 h", 1440), ("1-3 days", 4320), ("> 3 days", math.inf)]


def _r(x: float | None, n: int = 2) -> float | None:
    if x is None or (isinstance(x, float) and (math.isnan(x) or math.isinf(x))):
        return None
    return round(x, n)


def _split(s: str | None) -> list[str]:
    return [p.strip() for p in (s or "").split(",") if p.strip()]


class Ctx:
    def __init__(self, server_utc_offset: float = 0.0, display_tz: str = "UTC"):
        self.offset = timedelta(hours=server_utc_offset)
        try:
            self.tz = ZoneInfo(display_tz or "UTC")
        except Exception:
            self.tz = ZoneInfo("UTC")

    def utc(self, t: datetime) -> datetime:
        return t - self.offset

    def local(self, t: datetime) -> datetime:
        return self.utc(t).replace(tzinfo=ZoneInfo("UTC")).astimezone(self.tz).replace(tzinfo=None)


def session_of(hour_utc: int) -> str:
    for name, a, b in SESSIONS:
        if a <= hour_utc < b:
            return name
    return SESSIONS[-1][0]


def group_stats(nets: list[float], volumes: list[float] | None = None) -> dict:
    n = len(nets)
    wins = [x for x in nets if x > 0]
    losses = [x for x in nets if x < 0]
    gp, gl = sum(wins), -sum(losses)
    avg_win = gp / len(wins) if wins else 0.0
    avg_loss = -gl / len(losses) if losses else 0.0
    return {
        "trades": n,
        "wins": len(wins),
        "losses": len(losses),
        "breakeven": n - len(wins) - len(losses),
        "win_rate": _r(100 * len(wins) / n if n else 0.0, 1),
        "net": _r(sum(nets)),
        "gross_profit": _r(gp),
        "gross_loss": _r(gl),
        "profit_factor": _r(gp / gl, 2) if gl > 0 else (None if gp == 0 else None),
        "avg_win": _r(avg_win),
        "avg_loss": _r(avg_loss),
        "avg_trade": _r(sum(nets) / n if n else 0.0),
        "payoff_ratio": _r(avg_win / -avg_loss, 2) if avg_loss < 0 else None,
        "expectancy": _r(sum(nets) / n if n else 0.0),
        "best": _r(max(nets)) if nets else None,
        "worst": _r(min(nets)) if nets else None,
        "volume": _r(sum(volumes), 2) if volumes is not None else None,
    }


def _streaks(results: list[float]) -> dict:
    max_w = max_l = cur = 0
    for x in results:
        if x > 0:
            cur = cur + 1 if cur > 0 else 1
        elif x < 0:
            cur = cur - 1 if cur < 0 else -1
        else:
            continue
        max_w = max(max_w, cur)
        max_l = max(max_l, -cur)
    return {"max_win": max_w, "max_loss": max_l, "current": cur}


def _breakdown(rows: list[dict], key, order: list[str] | None = None, multi: bool = False) -> list[dict]:
    groups: dict[str, list[dict]] = defaultdict(list)
    for r in rows:
        k = key(r)
        for kk in (k if multi else [k]):
            if kk is None or kk == "":
                continue
            groups[str(kk)].append(r)
    keys = order if order else sorted(groups, key=lambda g: -sum(x["net"] for x in groups[g]))
    out = []
    for k in keys:
        g = groups.get(k, [])
        if order is None and not g:
            continue
        s = group_stats([x["net"] for x in g], [x["volume"] for x in g])
        out.append({"key": k, **s})
    return out


def compute(trades: list, cash: list, *, starting_balance: float = 0.0, ctx: Ctx | None = None,
            symbol: str | None = None, date_from: date | None = None, date_to: date | None = None) -> dict:
    """trades: Trade ORM objects (closed or open); cash: CashFlow ORM objects."""
    ctx = ctx or Ctx()
    closed = sorted((t for t in trades if t.close_time is not None), key=lambda t: (t.close_time, t.id or 0))
    open_trades = [t for t in trades if t.close_time is None]

    # 1) Account balance timeline over everything, so growth % uses the real balance.
    events = [(c.time, 0, c) for c in cash] + [(t.close_time, 1, t) for t in closed]
    events.sort(key=lambda e: (e[0], e[1]))
    balance = starting_balance
    deposits = withdrawals = 0.0
    bal_before: dict[int, float] = {}
    for _, kind, obj in events:
        if kind == 0:
            balance += obj.amount
            if obj.amount >= 0:
                deposits += obj.amount
            else:
                withdrawals += -obj.amount
        else:
            bal_before[id(obj)] = balance
            balance += obj.net

    # 2) Apply filters
    def keep(t) -> bool:
        if symbol and t.symbol != symbol:
            return False
        d = ctx.local(t.close_time).date()
        if date_from and d < date_from:
            return False
        if date_to and d > date_to:
            return False
        return True

    sel = [t for t in closed if keep(t)]

    rows = []
    for t in sel:
        lt_open = ctx.local(t.open_time)
        lt_close = ctx.local(t.close_time)
        j = t.journal
        rows.append({
            "t": t, "net": t.net, "volume": t.volume or 0.0,
            "close_local": lt_close, "open_local": lt_open,
            "session": session_of(ctx.utc(t.open_time).hour),
            "dur_min": max(0.0, (t.close_time - t.open_time).total_seconds() / 60.0),
            "bal_before": bal_before.get(id(t), 0.0),
            "setup": j.setup if j else None,
            "tags": _split(j.tags) if j else [],
            "mistakes": _split(j.mistakes) if j else [],
            "rating": j.rating if j else None,
            "followed_plan": j.followed_plan if j else None,
        })

    nets = [r["net"] for r in rows]

    # 3) Equity curve: cumulative P/L, time-weighted growth %, drawdowns
    equity = []
    cum = 0.0
    idx = 1.0
    peak_idx = 1.0
    peak_cum = 0.0
    max_dd_pct = 0.0
    max_dd_money = 0.0
    for r in rows:
        cum += r["net"]
        b = r["bal_before"]
        if b > 0:
            idx *= 1 + r["net"] / b
        peak_idx = max(peak_idx, idx)
        peak_cum = max(peak_cum, cum)
        dd_pct = (idx / peak_idx - 1) * 100 if peak_idx > 0 else 0.0
        dd_money = cum - peak_cum
        max_dd_pct = min(max_dd_pct, dd_pct)
        max_dd_money = min(max_dd_money, dd_money)
        equity.append({
            "time": r["close_local"].isoformat(timespec="minutes"),
            "ticket": r["t"].ticket,
            "net": _r(r["net"]),
            "cum_pnl": _r(cum),
            "balance": _r(b + r["net"]),
            "growth_pct": _r((idx - 1) * 100),
            "dd_pct": _r(dd_pct),
            "dd_money": _r(dd_money),
        })
    if len(equity) > 3000:  # keep payload small; always keep the last point
        step = math.ceil(len(equity) / 3000)
        equity = equity[::step] + ([equity[-1]] if (len(equity) - 1) % step else [])

    # 4) Daily / monthly / yearly
    daily_map: dict[date, list[dict]] = defaultdict(list)
    for r in rows:
        daily_map[r["close_local"].date()].append(r)
    daily = []
    for d in sorted(daily_map):
        g = daily_map[d]
        n = [x["net"] for x in g]
        start_bal = g[0]["bal_before"]
        daily.append({"date": d.isoformat(), "net": _r(sum(n)), "trades": len(g),
                      "wins": sum(1 for x in n if x > 0),
                      "pct": _r(100 * sum(n) / start_bal) if start_bal > 0 else None})

    def period(keyf):
        m: dict[str, list[dict]] = defaultdict(list)
        for r in rows:
            m[keyf(r["close_local"])].append(r)
        out = []
        for k in sorted(m):
            g = m[k]
            gidx = 1.0
            for x in g:
                if x["bal_before"] > 0:
                    gidx *= 1 + x["net"] / x["bal_before"]
            s = group_stats([x["net"] for x in g], [x["volume"] for x in g])
            out.append({"key": k, "growth_pct": _r((gidx - 1) * 100),
                        "start_balance": _r(g[0]["bal_before"]), **s})
        return out

    monthly = period(lambda d: d.strftime("%Y-%m"))
    yearly = period(lambda d: d.strftime("%Y"))
    weekly = period(lambda d: f"{d.isocalendar()[0]}-W{d.isocalendar()[1]:02d}")

    day_nets = [x["net"] for x in daily]
    day_streak = _streaks(day_nets)
    trade_streak = _streaks(nets)

    summary = group_stats(nets, [r["volume"] for r in rows])
    first = rows[0]["close_local"] if rows else None
    last = rows[-1]["close_local"] if rows else None
    summary.update({
        "starting_balance": _r(starting_balance),
        "deposits": _r(deposits),
        "withdrawals": _r(withdrawals),
        "balance": _r(balance),
        "growth_pct": _r((idx - 1) * 100) if rows else 0.0,
        "max_dd_pct": _r(max_dd_pct),
        "max_dd_money": _r(max_dd_money),
        "commission": _r(sum((r["t"].commission or 0) + (r["t"].fee or 0) for r in rows)),
        "swap": _r(sum(r["t"].swap or 0 for r in rows)),
        "avg_hold_min": _r(sum(r["dur_min"] for r in rows) / len(rows), 1) if rows else None,
        "first_trade": first.isoformat(timespec="minutes") if first else None,
        "last_trade": last.isoformat(timespec="minutes") if last else None,
        "trading_days": len(daily),
        "winning_days": sum(1 for x in day_nets if x > 0),
        "best_day": max(daily, key=lambda x: x["net"]) if daily else None,
        "worst_day": min(daily, key=lambda x: x["net"]) if daily else None,
        "best_month": max(monthly, key=lambda x: x["net"])["key"] if monthly else None,
        "trade_streak": trade_streak,
        "day_streak": day_streak,
        "open_trades": len(open_trades),
        "open_profit": _r(sum(t.net for t in open_trades)),
        "journaled": sum(1 for r in rows if r["t"].journal is not None),
        "recovery_factor": _r(summary_net / -max_dd_money, 2) if (summary_net := sum(nets)) and max_dd_money < 0 else None,
        "symbols": sorted({t.symbol for t in closed}),
    })

    def dur_bucket(r):
        for name, lim in DURATION_BUCKETS:
            if r["dur_min"] < lim:
                return name
        return DURATION_BUCKETS[-1][0]

    analysis = {
        "by_symbol": _breakdown(rows, lambda r: r["t"].symbol),
        "by_side": _breakdown(rows, lambda r: r["t"].side, ["buy", "sell"]),
        "by_session": _breakdown(rows, lambda r: r["session"], [s[0] for s in SESSIONS]),
        "by_weekday": _breakdown(rows, lambda r: WEEKDAYS[r["open_local"].weekday()], WEEKDAYS),
        "by_hour": _breakdown(rows, lambda r: f"{r['open_local'].hour:02d}", [f"{h:02d}" for h in range(24)]),
        "by_duration": _breakdown(rows, dur_bucket, [b[0] for b in DURATION_BUCKETS]),
        "by_setup": _breakdown(rows, lambda r: r["setup"]),
        "by_tag": _breakdown(rows, lambda r: r["tags"], multi=True),
        "by_mistake": _breakdown(rows, lambda r: r["mistakes"], multi=True),
        "by_rating": _breakdown(rows, lambda r: str(r["rating"]) if r["rating"] else None, ["1", "2", "3", "4", "5"]),
        "by_plan": _breakdown(rows, lambda r: None if r["followed_plan"] is None else ("Followed plan" if r["followed_plan"] else "Broke plan"), ["Followed plan", "Broke plan"]),
    }

    return {"summary": summary, "equity": equity, "daily": daily, "weekly": weekly,
            "monthly": monthly, "yearly": yearly, "analysis": analysis}
