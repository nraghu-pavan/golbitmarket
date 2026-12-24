import { useState } from 'react'
import { PageHeader } from '../components/Layout'
import { BreakdownBars, METRICS, type Metric } from '../components/charts'
import { Card, Empty, Segmented } from '../components/ui'
import { useStats } from '../lib/data'
import { money, pct, tone } from '../lib/format'
import type { GroupStats } from '../lib/types'
import { NoData, StatsError } from './Overview'

type Row = GroupStats & { key: string }

function Breakdown({ title, rows, metric, horizontal, note }: { title: string; rows: Row[]; metric: Metric; horizontal?: boolean; note?: string }) {
  const [view, setView] = useState<'chart' | 'table'>('chart')
  return (
    <Card title={title} right={<Segmented value={view} onChange={setView} options={[{ value: 'chart', label: 'Chart' }, { value: 'table', label: 'Table' }]} />}>
      {view === 'chart' ? <BreakdownBars rows={rows} metric={metric} horizontal={horizontal} /> : <StatsTable rows={rows} />}
      {note && <p className="mt-2 text-xs text-ink-3">{note}</p>}
    </Card>
  )
}

function StatsTable({ rows }: { rows: Row[] }) {
  const r = rows.filter((x) => x.trades > 0)
  if (!r.length) return <Empty>No trades in this group yet.</Empty>
  return (
    <div className="max-h-72 overflow-auto">
      <table className="num w-full text-sm">
        <thead className="sticky top-0 bg-panel text-xs text-ink-2">
          <tr className="border-b border-line text-right">
            <th className="py-1.5 text-left font-medium">Group</th><th className="font-medium">Trades</th><th className="font-medium">Win %</th>
            <th className="font-medium">Net</th><th className="font-medium">Avg</th><th className="font-medium">PF</th>
          </tr>
        </thead>
        <tbody>
          {r.map((x) => (
            <tr key={x.key} className="border-b border-line/60 text-right">
              <td className="py-1.5 text-left">{x.key}</td><td>{x.trades}</td><td>{pct(x.win_rate, { digits: 0 })}</td>
              <td className={tone(x.net)}>{money(x.net, { sign: true })}</td><td className={tone(x.avg_trade)}>{money(x.avg_trade)}</td>
              <td>{x.profit_factor ?? '—'}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

export default function Analysis() {
  const { data, error, isLoading } = useStats()
  const [metric, setMetric] = useState<Metric>('net')
  const head = (
    <PageHeader title="Analysis" />
  )
  if (error) return <div>{head}<StatsError error={error} /></div>
  if (isLoading || !data) return <div>{head}<Card><Empty>Loading…</Empty></Card></div>
  if (!data.summary.trades) return <div>{head}<NoData /></div>
  const a = data.analysis
  return (
    <div className="space-y-4">
      {head}
      <div className="flex items-center gap-3 text-sm text-ink-2">
        Show <Segmented<Metric> value={metric} onChange={setMetric} options={METRICS} />
      </div>
      <div className="grid gap-4 lg:grid-cols-2">
        <Breakdown title="By symbol" rows={a.by_symbol} metric={metric} horizontal />
        <Breakdown title="By session (entry time)" rows={a.by_session} metric={metric}
          note="Sessions use UTC hours: Asia 00-07, London 07-12, overlap 12-16, New York 16-21." />
        <Breakdown title="By weekday" rows={a.by_weekday} metric={metric} />
        <Breakdown title="By hour of entry" rows={a.by_hour} metric={metric} note="Hours in the display time zone from Settings." />
        <Breakdown title="By holding time" rows={a.by_duration} metric={metric} />
        <Breakdown title="Buy vs sell" rows={a.by_side} metric={metric} />
      </div>
      <h2 className="pt-2 text-base font-semibold">From your journal</h2>
      <div className="grid gap-4 lg:grid-cols-2">
        <Breakdown title="By setup" rows={a.by_setup} metric={metric} horizontal />
        <Breakdown title="Cost of mistakes" rows={a.by_mistake} metric={metric} horizontal note="A trade with two mistakes counts in both." />
        <Breakdown title="By tag" rows={a.by_tag} metric={metric} horizontal />
        <Breakdown title="By self-rating" rows={a.by_rating} metric={metric} />
        <Breakdown title="Followed plan?" rows={a.by_plan} metric={metric} />
      </div>
    </div>
  )
}
