import { useState } from 'react'
import { PageHeader } from '../components/Layout'
import { BreakdownBars, CalendarHeatmap, METRICS, type Metric } from '../components/charts'
import { Card, Empty, Segmented, Stat } from '../components/ui'
import { useStats } from '../lib/data'
import { money, pct, tone } from '../lib/format'
import type { PeriodRow } from '../lib/types'
import { NoData, StatsError } from './Overview'

type Period = 'monthly' | 'weekly' | 'yearly'

export default function Progress() {
  const { data, error, isLoading } = useStats()
  const [period, setPeriod] = useState<Period>('monthly')
  const [metric, setMetric] = useState<Metric>('net')
  if (error) return <div><PageHeader title="Progress" /><StatsError error={error} /></div>
  if (isLoading || !data) return <div><PageHeader title="Progress" /><Card><Empty>Loading…</Empty></Card></div>
  if (!data.summary.trades) return <div><PageHeader title="Progress" /><NoData /></div>
  const s = data.summary
  const rows: PeriodRow[] = data[period]
  const posMonths = data.monthly.filter((m) => m.net > 0).length
  return (
    <div className="space-y-4">
      <PageHeader title="Progress" />
      <div className="grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-6">
        <Stat label="Profitable months" value={`${posMonths} / ${data.monthly.length}`} sub={s.best_month ? `Best: ${s.best_month}` : undefined} />
        <Stat label="Winning days" value={`${s.winning_days} / ${s.trading_days}`} sub={pct(s.trading_days ? (100 * s.winning_days) / s.trading_days : 0, { digits: 0 })} />
        <Stat label="Best day" value={money(s.best_day?.net, { sign: true })} valueClass="text-pos" sub={s.best_day?.date} />
        <Stat label="Worst day" value={money(s.worst_day?.net, { sign: true })} valueClass="text-neg" sub={s.worst_day?.date} />
        <Stat label="Green-day streak" value={s.day_streak.max_win} sub={`Red-day streak ${s.day_streak.max_loss}`} />
        <Stat label="Current day streak" value={`${Math.abs(s.day_streak.current)} ${s.day_streak.current >= 0 ? 'green' : 'red'}`}
          valueClass={s.day_streak.current >= 0 ? 'text-pos' : 'text-neg'} />
      </div>

      <Card title="Daily P/L calendar">
        <CalendarHeatmap days={data.daily} />
      </Card>

      <Card
        title="Results by period"
        right={
          <div className="flex flex-wrap gap-2">
            <Segmented<Metric> value={metric} onChange={setMetric} options={METRICS} />
            <Segmented<Period> value={period} onChange={setPeriod}
              options={[{ value: 'weekly', label: 'Weekly' }, { value: 'monthly', label: 'Monthly' }, { value: 'yearly', label: 'Yearly' }]} />
          </div>
        }
      >
        <BreakdownBars rows={period === 'weekly' ? rows.slice(-26) : rows} metric={metric} height={260} />
        <div className="mt-4 overflow-x-auto">
          <table className="num w-full text-sm">
            <thead className="text-xs text-ink-2">
              <tr className="border-b border-line text-right">
                <th className="py-2 text-left font-medium">Period</th>
                <th className="font-medium">Trades</th>
                <th className="font-medium">Win %</th>
                <th className="font-medium">Net P/L</th>
                <th className="font-medium">Return</th>
                <th className="font-medium">PF</th>
                <th className="font-medium">Best</th>
                <th className="font-medium">Worst</th>
              </tr>
            </thead>
            <tbody>
              {[...rows].reverse().map((r) => (
                <tr key={r.key} className="border-b border-line/60 text-right">
                  <td className="py-1.5 text-left">{r.key}</td>
                  <td>{r.trades}</td>
                  <td>{pct(r.win_rate, { digits: 0 })}</td>
                  <td className={tone(r.net)}>{money(r.net, { sign: true })}</td>
                  <td className={tone(r.growth_pct)}>{pct(r.growth_pct, { sign: true })}</td>
                  <td>{r.profit_factor ?? '—'}</td>
                  <td className="text-pos">{money(r.best)}</td>
                  <td className="text-neg">{money(r.worst)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  )
}
