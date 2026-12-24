import { Link } from 'react-router-dom'
import { PageHeader } from '../components/Layout'
import { BreakdownBars, DrawdownChart, EquityChart } from '../components/charts'
import { Card, Empty, Stat } from '../components/ui'
import { useData, useFilteredTrades, useStats } from '../lib/data'
import { dateTime, duration, money, pct, tone } from '../lib/format'

export function NoData() {
  const { isAdmin } = useData()
  return (
    <Card>
      <Empty>
        <p className="mb-3 text-base text-ink">No trades yet.</p>
        {isAdmin ? (
          <p>Go to <Link to="/import" className="text-accent underline">Import</Link> to upload your MT5 or Exness history, or load the sample data.</p>
        ) : (
          <p>Log in as admin to import your trade history.</p>
        )}
      </Empty>
    </Card>
  )
}

export function StatsError({ error }: { error: unknown }) {
  return <Card><Empty><span className="text-neg">Could not load statistics: {error instanceof Error ? error.message : String(error)}</span><br />Is the API running on port 8000?</Empty></Card>
}

export default function Overview() {
  const { data, error, isLoading } = useStats()
  const trades = useFilteredTrades()
  const recent = trades.filter((t) => t.status === 'closed').slice(0, 8)

  return (
    <div>
      <PageHeader title="Overview" />
      {error ? <StatsError error={error} /> : isLoading || !data ? <Card><Empty>Loading…</Empty></Card> : data.summary.trades === 0 ? <NoData /> : (
        <div className="space-y-4">
          <div className="grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-6">
            <Stat label="Growth" value={pct(data.summary.growth_pct, { sign: true })} valueClass={tone(data.summary.growth_pct)}
              sub="Time-weighted, ignores deposits" hint="Compounded return per trade on the balance at that time, so deposits and withdrawals don't count as profit." />
            <Stat label="Net profit" value={money(data.summary.net, { sign: true })} valueClass={tone(data.summary.net)}
              sub={`Balance ${money(data.summary.balance)}`} />
            <Stat label="Win rate" value={pct(data.summary.win_rate, { digits: 1 })} sub={`${data.summary.wins} W · ${data.summary.losses} L`} />
            <Stat label="Profit factor" value={data.summary.profit_factor ?? '—'} sub={`Payoff ${data.summary.payoff_ratio ?? '—'}`}
              hint="Gross profit divided by gross loss. Above 1.5 is solid." />
            <Stat label="Max drawdown" value={pct(data.summary.max_dd_pct)} valueClass="text-neg" sub={money(data.summary.max_dd_money)} />
            <Stat label="Trades" value={data.summary.trades} sub={`${data.summary.trading_days} trading days`} />
          </div>

          <div className="grid gap-4 xl:grid-cols-3">
            <Card title="Account growth" className="xl:col-span-2">
              <EquityChart data={data.equity} />
            </Card>
            <Card title="Key numbers">
              <dl className="num grid grid-cols-2 gap-x-4 gap-y-2.5 text-sm">
                <Row k="Expectancy / trade" v={money(data.summary.expectancy)} cls={tone(data.summary.expectancy)} />
                <Row k="Avg win" v={money(data.summary.avg_win)} cls="text-pos" />
                <Row k="Avg loss" v={money(data.summary.avg_loss)} cls="text-neg" />
                <Row k="Best trade" v={money(data.summary.best)} cls="text-pos" />
                <Row k="Worst trade" v={money(data.summary.worst)} cls="text-neg" />
                <Row k="Avg hold time" v={duration(data.summary.avg_hold_min)} />
                <Row k="Lots traded" v={String(data.summary.volume ?? '—')} />
                <Row k="Commission + swap" v={money(data.summary.commission + data.summary.swap)} />
                <Row k="Deposits" v={money(data.summary.deposits)} />
                <Row k="Withdrawals" v={money(data.summary.withdrawals)} />
                <Row k="Recovery factor" v={String(data.summary.recovery_factor ?? '—')} />
                <Row k="Journaled" v={`${data.summary.journaled} / ${data.summary.trades}`} />
              </dl>
            </Card>
          </div>

          <div className="grid gap-4 xl:grid-cols-3">
            <Card title="Drawdown" className="xl:col-span-2"><DrawdownChart data={data.equity} /></Card>
            <Card title="Streaks">
              <div className="grid grid-cols-3 gap-3 text-center">
                <Streak label="Best win run" v={data.summary.trade_streak.max_win} cls="text-pos" />
                <Streak label="Worst loss run" v={data.summary.trade_streak.max_loss} cls="text-neg" />
                <Streak label="Current" v={Math.abs(data.summary.trade_streak.current)}
                  cls={data.summary.trade_streak.current >= 0 ? 'text-pos' : 'text-neg'}
                  suffix={data.summary.trade_streak.current >= 0 ? 'W' : 'L'} />
              </div>
              <p className="mt-3 text-xs text-ink-3">Counted in trades. Day streaks are on the Progress page.</p>
            </Card>
          </div>

          <div className="grid gap-4 xl:grid-cols-3">
            <Card title="Monthly net P/L" className="xl:col-span-2" right={<Link to="/progress" className="text-xs text-accent">Progress →</Link>}>
              <BreakdownBars rows={data.monthly} metric="net" height={220} />
            </Card>
            <Card title="Recent trades" right={<Link to="/journal" className="text-xs text-accent">Journal →</Link>} pad={false}>
              {recent.length === 0 ? <Empty>None</Empty> : (
                <ul className="divide-y divide-line">
                  {recent.map((t) => (
                    <li key={t.id} className="flex items-center justify-between px-4 py-2 text-sm">
                      <div className="min-w-0">
                        <div className="font-medium">{t.symbol} <span className={t.side === 'buy' ? 'text-pos' : 'text-neg'}>{t.side}</span> <span className="text-ink-3">{t.volume}</span></div>
                        <div className="text-xs text-ink-3">{dateTime(t.close_time)}</div>
                      </div>
                      <div className={`num font-medium ${tone(t.net)}`}>{money(t.net, { sign: true })}</div>
                    </li>
                  ))}
                </ul>
              )}
            </Card>
          </div>
        </div>
      )}
    </div>
  )
}

function Row({ k, v, cls }: { k: string; v: string; cls?: string }) {
  return (
    <>
      <dt className="text-ink-2">{k}</dt>
      <dd className={`text-right font-medium ${cls || ''}`}>{v}</dd>
    </>
  )
}

function Streak({ label, v, cls, suffix }: { label: string; v: number; cls: string; suffix?: string }) {
  return (
    <div className="rounded-lg bg-panel-2 p-3">
      <div className={`num text-2xl font-semibold ${cls}`}>{v}{suffix && <span className="ml-0.5 text-sm">{suffix}</span>}</div>
      <div className="mt-1 text-xs text-ink-2">{label}</div>
    </div>
  )
}
